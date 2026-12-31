"""저장소 계층: JSONL 파일을 읽고 쓴다.

- 파일은 4개로 나눠 저장한다: transactions / categories / budgets / recurring (.jsonl)
- 읽을 때는 파일 전체를 한 번에 올리지 않고, 제너레이터로 한 줄씩 내어준다.
- 고치거나 지울 때는 임시 파일에 다 쓴 뒤 한 번에 바꾼다 (원자적 교체).
"""

import csv
import json
import os
import re
import tempfile
import zipfile
from datetime import datetime
from itertools import chain
from pathlib import Path
from typing import Any, Callable, Iterable, Iterator, TypeVar

from budget_app.errors import StorageError, ValidationError
from budget_app.models import Budget, Category, RecurringRule, Transaction

TRANSACTIONS_FILE = "transactions.jsonl"
CATEGORIES_FILE = "categories.jsonl"
BUDGETS_FILE = "budgets.jsonl"
RECURRING_FILE = "recurring.jsonl"
DATA_FILES: tuple[str, ...] = (TRANSACTIONS_FILE, CATEGORIES_FILE, BUDGETS_FILE, RECURRING_FILE)
BACKUP_DIR = "backups"
DEFAULT_CATEGORIES: tuple[str, ...] = ("food", "transport", "rent", "salary", "etc")
ID_PREFIX = "TX-"
RULE_PREFIX = "RC-"
CSV_COLUMNS: tuple[str, ...] = ("date", "type", "category", "amount", "memo", "tags")
CSV_REQUIRED: tuple[str, ...] = ("date", "type", "category", "amount")

# JSON 한 줄에서 "id" 값만 찾는 규칙. 줄 전체를 해석(json.loads)하지 않아도 id를 알 수 있다.
# 메모 안에 "id" 라는 글자가 있어도 JSON 에서는 \" 로 바뀌어 저장되므로 헷갈리지 않는다.
ID_PATTERN = re.compile(r'"id"\s*:\s*"([^"\\]+)"')

# JSON 한 줄에서 "date" 값의 'YYYY-MM' 부분만 찾는 규칙.
MONTH_PATTERN = re.compile(r'"date"\s*:\s*"(\d{4}-\d{2})-\d{2}"')

T = TypeVar("T")


# ==================================================
# JSONL 공통 도구 (모든 저장 파일을 이 함수들로 읽고 쓴다)
# ==================================================

def iter_lines(path: Path) -> Iterator[tuple[int, str]]:
    """파일을 한 줄씩 읽어 (줄 번호, 내용)을 내어준다. 빈 줄은 건너뛴다 (제너레이터)."""
    if not path.exists():
        return
    try:
        with path.open("r", encoding="utf-8-sig") as file:      # 메모장이 맨 앞에 붙이는 표시(BOM)도 허용
            for line_no, line in enumerate(file, start=1):
                line = line.strip()
                if line:
                    yield line_no, line
    except UnicodeDecodeError:
        raise StorageError(
            f"{path.name} 파일의 글자를 읽을 수 없습니다.",
            hint="파일을 직접 고쳤다면 UTF-8 형식으로 다시 저장하세요.",
        ) from None


def broken_line_error(path: Path, line_no: int) -> StorageError:
    """몇 번째 줄이 망가졌는지 알려주는 오류를 만든다."""
    return StorageError(
        f"{path.name} {line_no}번째 줄을 읽을 수 없습니다.",
        hint="파일을 직접 고쳤다면 그 줄의 JSON 형식과 빠진 항목을 확인하세요.",
    )


def parse_line(path: Path, line_no: int, line: str) -> dict[str, Any]:
    """JSON 한 줄을 dict 로 바꾼다. 형식이 틀리면 몇 번째 줄인지 알려준다."""
    try:
        data = json.loads(line)
    except json.JSONDecodeError:
        raise broken_line_error(path, line_no) from None
    if not isinstance(data, dict):
        raise broken_line_error(path, line_no)
    return data


def parse_record(path: Path, line_no: int, line: str, build: Callable[[dict[str, Any]], T]) -> T:
    """JSON 한 줄을 build 로 데이터 객체로 만든다. 항목이 빠졌거나 값이 이상하면 줄 번호를 알려준다."""
    data = parse_line(path, line_no, line)
    try:
        return build(data)
    except (KeyError, TypeError, ValueError):
        raise broken_line_error(path, line_no) from None


def read_records(path: Path, build: Callable[[dict[str, Any]], T]) -> Iterator[T]:
    """JSONL 파일을 한 줄씩 읽어 데이터 객체를 하나씩 내어준다 (제너레이터)."""
    for line_no, line in iter_lines(path):
        yield parse_record(path, line_no, line, build)


def read_jsonl(path: Path) -> Iterator[dict[str, Any]]:
    """JSONL 파일을 한 줄씩 읽어 dict를 하나씩 내어준다 (제너레이터)."""
    for line_no, line in iter_lines(path):
        yield parse_line(path, line_no, line)    # 한 줄 건네주고, 다음 요청까지 기다린다


def line_id(path: Path, line_no: int, line: str) -> str:
    """JSON 한 줄에서 id 값만 빠르게 꺼낸다. (규칙에 안 맞으면 줄 전체를 해석해서 찾는다)"""
    match = ID_PATTERN.search(line)
    if match:
        return match.group(1)
    data = parse_line(path, line_no, line)
    if "id" not in data:
        raise broken_line_error(path, line_no)
    return str(data["id"])


def append_jsonl(path: Path, record: dict[str, Any]) -> None:
    """파일 맨 끝에 한 줄을 덧붙인다."""
    with path.open("a", encoding="utf-8") as file:
        file.write(to_line(record) + "\n")


def rewrite_lines(path: Path, lines: Iterable[str], keep: Callable[[], bool] = lambda: True) -> bool:
    """임시 파일에 전부 쓴 뒤, 원래 파일과 한 번에 바꾼다 (원자적 교체).

    다 쓴 뒤 keep() 이 False 면 바꾸지 않고 임시 파일만 지운다. 바꿨으면 True.
    """
    fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=path.stem + "-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as tmp:
            for line in lines:
                tmp.write(line + "\n")
        if not keep():
            Path(tmp_name).unlink(missing_ok=True)
            return False
        os.replace(tmp_name, path)            # 이 순간 한 번에 교체된다
        return True
    except BaseException:
        Path(tmp_name).unlink(missing_ok=True)   # 실패하면 임시 파일만 지우고, 원본은 그대로
        raise


def to_line(record: dict[str, Any]) -> str:
    """dict 를 JSON 한 줄로 바꾼다."""
    return json.dumps(record, ensure_ascii=False)


def rewrite_jsonl(path: Path, records: Iterable[dict[str, Any]]) -> None:
    """dict 목록으로 파일 전체를 원자적으로 바꾼다. (카테고리 · 예산 · 반복 내역처럼 작은 파일용)"""
    rewrite_lines(path, (to_line(record) for record in records))


# ==================================================
# CSV 도구 (import / export 에서 쓴다)
# ==================================================

def read_csv(path: Path) -> Iterator[tuple[int, dict[str, str]]]:
    """CSV를 한 줄씩 읽어 (줄 번호, 내용)을 하나씩 내어준다 (제너레이터)."""
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as file:
            reader = csv.DictReader(file)
            missing = [name for name in CSV_REQUIRED if name not in (reader.fieldnames or [])]
            if missing:
                raise ValidationError(
                    f"{path.name} 첫 줄에 필요한 제목이 없습니다: {', '.join(missing)}",
                    hint="첫 줄을 이렇게 쓰세요: " + ",".join(CSV_COLUMNS),
                )
            for row in reader:
                yield reader.line_num, {name: row.get(name) or "" for name in CSV_COLUMNS}
    except UnicodeDecodeError:
        raise ValidationError(
            f"{path.name} 파일의 글자를 읽을 수 없습니다.",
            hint="파일을 UTF-8 형식의 CSV로 다시 저장하세요.",
        ) from None
    except csv.Error:
        raise ValidationError(
            f"{path.name} 파일은 올바른 CSV가 아닙니다.",
            hint="쉼표로 나눈 CSV 파일인지 확인하세요.",
        ) from None
    except OSError as error:
        raise StorageError(
            f"{path} 파일을 열 수 없습니다. ({error.strerror})",
            hint="파일 이름과 위치가 맞는지 확인하세요.",
        ) from None


def write_csv(path: Path, transactions: Iterable[Transaction]) -> int:
    """거래를 한 건씩 CSV로 쓰고, 쓴 건수를 돌려준다.

    임시 파일에 다 쓴 뒤 한 번에 바꾼다. 중간에 실패하면 원래 있던 CSV는 그대로 남는다.
    """
    count = 0
    tmp_path = path.with_name(path.name + ".tmp")
    try:
        with tmp_path.open("w", encoding="utf-8", newline="") as file:
            writer = csv.writer(file)
            writer.writerow(CSV_COLUMNS)
            for tx in transactions:
                writer.writerow([tx.date, tx.type, tx.category, tx.amount, tx.memo, ",".join(tx.tags)])
                count += 1
        os.replace(tmp_path, path)
    except OSError as error:
        raise StorageError(
            f"{path} 파일을 저장할 수 없습니다. ({error.strerror})",
            hint="폴더가 있는지, 파일이 다른 프로그램에서 열려 있지 않은지 확인하세요.",
        ) from None
    finally:
        if tmp_path.is_file():               # 성공하면 이미 옮겨져서 없다. 남아 있으면 실패한 것
            tmp_path.unlink()
    return count


# ==================================================
# 거래 파일
# ==================================================

class TransactionRepository:
    """거래 파일(transactions.jsonl)을 관리한다."""

    def __init__(self, data_dir: Path) -> None:
        self.path = data_dir / TRANSACTIONS_FILE

    def iter_all(self) -> Iterator[Transaction]:
        """저장된 순서대로 거래를 하나씩 내어준다 (제너레이터)."""
        yield from read_records(self.path, Transaction.from_dict)

    def iter_month(self, month: str) -> Iterator[Transaction]:
        """한 달('YYYY-MM')의 거래만 내어준다 (제너레이터).

        날짜 부분만 먼저 확인해서, 다른 달인 것이 확실한 줄은 JSON 해석 없이 건너뛴다.
        날짜를 찾을 수 없는 줄은 건너뛰지 않고 해석해서, 망가진 줄이면 오류로 알린다.
        """
        for line_no, line in iter_lines(self.path):
            match = MONTH_PATTERN.search(line)
            if match and match.group(1) != month:
                continue
            tx = parse_record(self.path, line_no, line, Transaction.from_dict)
            if tx.month == month:
                yield tx

    def next_id(self) -> str:
        """저장된 거래 중 가장 큰 번호 + 1 로 새 id를 만든다.

        줄마다 JSON 전체를 해석하지 않고 id 부분만 꺼내서 빠르게 센다.
        """
        last = 0
        for line_no, line in iter_lines(self.path):
            number = line_id(self.path, line_no, line).removeprefix(ID_PREFIX)
            if not number.isdecimal():
                raise broken_line_error(self.path, line_no)
            last = max(last, int(number))
        return f"{ID_PREFIX}{last + 1:06d}"

    def add(self, tx: Transaction) -> None:
        """새 거래를 맨 끝에 한 줄 덧붙인다."""
        append_jsonl(self.path, tx.to_dict())

    def add_many(self, transactions: Iterable[Transaction]) -> None:
        """여러 거래를 한꺼번에 추가한다. 중간에 문제가 생기면 하나도 저장하지 않는다.

        기존 줄은 해석하지 않고 그대로 복사한 뒤, 새 줄을 붙여 한 번에 교체한다.
        """
        existing = (line for _, line in iter_lines(self.path))
        rewrite_lines(self.path, chain(existing, (to_line(tx.to_dict()) for tx in transactions)))

    def get(self, tx_id: str) -> Transaction | None:
        """id로 거래 하나를 찾는다. 없으면 None. (id가 맞는 줄만 해석한다)"""
        for line_no, line in iter_lines(self.path):
            if line_id(self.path, line_no, line) == tx_id:
                return parse_record(self.path, line_no, line, Transaction.from_dict)  # 찾는 순간 멈춘다
        return None

    def _rewrite_one(self, tx_id: str, replacement: str | None) -> bool:
        """id가 같은 줄 하나를 replacement 로 바꾸거나(None 이면 지우고), 나머지 줄은 그대로 복사한다.

        파일을 한 번만 훑는다. 그 id가 없으면 파일을 바꾸지 않고 False.
        """
        found = False

        def lines() -> Iterator[str]:
            nonlocal found
            for line_no, line in iter_lines(self.path):
                if not found and line_id(self.path, line_no, line) == tx_id:
                    found = True
                    if replacement is not None:
                        yield replacement
                    continue
                yield line                          # 바뀌지 않는 줄은 해석 없이 그대로

        return rewrite_lines(self.path, lines(), keep=lambda: found)

    def update(self, new_tx: Transaction) -> bool:
        """같은 id의 거래를 새 내용으로 바꾼다. 성공하면 True, 없는 id면 False."""
        return self._rewrite_one(new_tx.id, to_line(new_tx.to_dict()))

    def delete(self, tx_id: str) -> bool:
        """id에 해당하는 거래를 지운다. 성공하면 True, 없는 id면 False."""
        return self._rewrite_one(tx_id, None)


# ==================================================
# 카테고리 파일
# ==================================================

class CategoryStore:
    """카테고리 파일(categories.jsonl)을 관리한다."""

    def __init__(self, data_dir: Path) -> None:
        self.path = data_dir / CATEGORIES_FILE

    def names(self) -> list[str]:
        """카테고리 이름 목록 (개수가 적어서 목록으로 돌려준다)."""
        return [category.name for category in read_records(self.path, Category.from_dict)]

    def exists(self, name: str) -> bool:
        return any(data.get("name") == name for data in read_jsonl(self.path))

    def add(self, name: str) -> None:
        append_jsonl(self.path, Category(name).to_dict())

    def remove(self, name: str) -> None:
        rewrite_jsonl(self.path, (data for data in read_jsonl(self.path) if data.get("name") != name))

    def ensure_defaults(self) -> bool:
        """카테고리가 하나도 없으면 기본 카테고리를 만든다. 만들었으면 True."""
        if any(True for _ in read_jsonl(self.path)):
            return False
        rewrite_jsonl(self.path, (Category(name).to_dict() for name in DEFAULT_CATEGORIES))
        return True


# ==================================================
# 예산 파일
# ==================================================

class BudgetStore:
    """예산 파일(budgets.jsonl)을 관리한다."""

    def __init__(self, data_dir: Path) -> None:
        self.path = data_dir / BUDGETS_FILE

    def get(self, month: str) -> Budget | None:
        for budget in read_records(self.path, Budget.from_dict):
            if budget.month == month:
                return budget
        return None

    def set(self, budget: Budget) -> None:
        """같은 달 예산이 있으면 바꾸고, 없으면 새로 추가한다."""
        others = (data for data in read_jsonl(self.path) if data.get("month") != budget.month)
        rewrite_jsonl(self.path, chain(others, [budget.to_dict()]))


# ==================================================
# 반복 내역 파일
# ==================================================

class RecurringStore:
    """반복 규칙 파일(recurring.jsonl)을 관리한다."""

    def __init__(self, data_dir: Path) -> None:
        self.path = data_dir / RECURRING_FILE

    def iter_all(self) -> Iterator[RecurringRule]:
        """저장된 순서대로 규칙을 하나씩 내어준다 (제너레이터)."""
        yield from read_records(self.path, RecurringRule.from_dict)

    def next_id(self) -> str:
        """저장된 규칙 중 가장 큰 번호 + 1 로 새 id를 만든다."""
        last = max((int(rule.id.removeprefix(RULE_PREFIX)) for rule in self.iter_all()), default=0)
        return f"{RULE_PREFIX}{last + 1:03d}"

    def add(self, rule: RecurringRule) -> None:
        append_jsonl(self.path, rule.to_dict())

    def remove(self, rule_id: str) -> None:
        rewrite_jsonl(self.path, (rule.to_dict() for rule in self.iter_all() if rule.id != rule_id))

    def replace_all(self, rules: Iterable[RecurringRule]) -> None:
        """규칙 전체를 새 내용으로 바꾼다."""
        rewrite_jsonl(self.path, (rule.to_dict() for rule in rules))


# ==================================================
# 처음 실행할 때 준비
# ==================================================

def prepare_data_dir(data_dir: Path) -> list[str]:
    """데이터 폴더와 저장 파일을 준비한다. 새로 만든 것을 안내 메시지 목록으로 돌려준다."""
    messages: list[str] = []
    try:
        if not data_dir.exists():
            data_dir.mkdir(parents=True)
            messages.append(f"데이터 폴더를 만들었습니다: {data_dir}")
        for name in DATA_FILES:
            path = data_dir / name
            if not path.exists():
                path.touch()
                messages.append(f"저장 파일을 만들었습니다: {path}")
    except OSError as error:
        raise StorageError(
            f"데이터 폴더를 준비할 수 없습니다: {data_dir} ({error.strerror})",
            hint="-data-dir 로 쓰기 권한이 있는 다른 폴더를 지정해 보세요.",
        ) from None

    if CategoryStore(data_dir).ensure_defaults():
        messages.append("기본 카테고리를 만들었습니다: " + ", ".join(DEFAULT_CATEGORIES))
    return messages


# ==================================================
# 백업
# ==================================================

def create_backup(data_dir: Path) -> Path:
    """저장 파일을 모두 시각이 들어간 zip 파일 하나로 묶고, 그 위치를 돌려준다."""
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    path = data_dir / BACKUP_DIR / f"backup-{timestamp}.zip"
    try:
        path.parent.mkdir(exist_ok=True)
        with zipfile.ZipFile(path, "x", zipfile.ZIP_DEFLATED) as archive:
            for name in DATA_FILES:
                archive.write(data_dir / name, arcname=name)
    except OSError as error:
        raise StorageError(
            f"백업 파일을 만들 수 없습니다: {path} ({error.strerror})",
            hint="잠시 뒤 다시 하거나, 폴더에 쓰기 권한이 있는지 확인하세요.",
        ) from None
    return path
