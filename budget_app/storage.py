"""저장소 계층 (창고): JSONL 파일을 읽고 쓴다.

- 파일은 4개로 나눠 저장한다: transactions / categories / budgets / recurring (.jsonl)
- 읽을 때는 파일 전체를 한 번에 올리지 않고, 제너레이터로 한 줄씩 내어준다.
- 고치거나 지울 때는 임시 파일에 다 쓴 뒤 한 번에 바꿔치기한다 (원자적 교체).
"""

import csv
import json
import os
import tempfile
import zipfile
from datetime import datetime
from itertools import chain
from pathlib import Path
from typing import Any, Iterable, Iterator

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


# ==================================================
# JSONL 공통 도구 (모든 공책이 이 도구로 읽고 쓴다)
# ==================================================

def read_jsonl(path: Path) -> Iterator[dict[str, Any]]:
    """JSONL 파일을 한 줄씩 읽어 dict를 하나씩 내어준다 (제너레이터)."""
    if not path.exists():
        return
    with path.open("r", encoding="utf-8") as file:
        for line_no, line in enumerate(file, start=1):
            line = line.strip()
            if not line:                      # 빈 줄은 건너뛴다
                continue
            try:
                yield json.loads(line)        # 📖 한 줄 건네주고, 다음 요청까지 기다린다
            except json.JSONDecodeError:
                raise StorageError(
                    f"{path.name} {line_no}번째 줄을 읽을 수 없습니다.",
                    hint="파일을 직접 고쳤다면 그 줄의 JSON 형식을 확인하세요.",
                ) from None


def append_jsonl(path: Path, record: dict[str, Any]) -> None:
    """파일 맨 끝에 한 줄을 덧붙인다."""
    with path.open("a", encoding="utf-8") as file:
        file.write(json.dumps(record, ensure_ascii=False) + "\n")


def rewrite_jsonl(path: Path, records: Iterable[dict[str, Any]]) -> None:
    """임시 파일에 전부 쓴 뒤, 원래 파일과 한 번에 바꿔치기한다 (원자적 교체)."""
    fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=path.stem + "-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as tmp:
            for record in records:
                tmp.write(json.dumps(record, ensure_ascii=False) + "\n")
        os.replace(tmp_name, path)            # 🔄 이 순간 한 번에 교체된다
    except BaseException:
        Path(tmp_name).unlink(missing_ok=True)   # 실패하면 임시 파일만 지우고, 원본은 그대로
        raise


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
    """거래를 한 건씩 CSV로 쓰고, 쓴 건수를 돌려준다."""
    count = 0
    try:
        with path.open("w", encoding="utf-8", newline="") as file:
            writer = csv.writer(file)
            writer.writerow(CSV_COLUMNS)
            for tx in transactions:
                writer.writerow([tx.date, tx.type, tx.category, tx.amount, tx.memo, ",".join(tx.tags)])
                count += 1
    except OSError as error:
        raise StorageError(
            f"{path} 파일을 저장할 수 없습니다. ({error.strerror})",
            hint="폴더가 있는지, 파일이 다른 프로그램에서 열려 있지 않은지 확인하세요.",
        ) from None
    return count


# ==================================================
# 📗 거래 공책
# ==================================================

class TransactionRepository:
    """거래 공책(transactions.jsonl)을 관리한다."""

    def __init__(self, data_dir: Path) -> None:
        self.path = data_dir / TRANSACTIONS_FILE

    def iter_all(self) -> Iterator[Transaction]:
        """저장된 순서대로 거래를 하나씩 내어준다 (제너레이터)."""
        for data in read_jsonl(self.path):
            yield Transaction.from_dict(data)

    def next_id(self) -> str:
        """저장된 거래 중 가장 큰 번호 + 1 로 새 id를 만든다."""
        last = 0
        for tx in self.iter_all():
            last = max(last, int(tx.id.removeprefix(ID_PREFIX)))
        return f"{ID_PREFIX}{last + 1:06d}"

    def add(self, tx: Transaction) -> None:
        """새 거래를 맨 끝에 한 줄 덧붙인다."""
        append_jsonl(self.path, tx.to_dict())

    def add_many(self, transactions: Iterable[Transaction]) -> None:
        """여러 거래를 한꺼번에 추가한다. 중간에 문제가 생기면 하나도 저장하지 않는다."""
        rewrite_jsonl(self.path, (tx.to_dict() for tx in chain(self.iter_all(), transactions)))

    def get(self, tx_id: str) -> Transaction | None:
        """id로 거래 하나를 찾는다. 없으면 None."""
        for tx in self.iter_all():
            if tx.id == tx_id:
                return tx                     # 찾는 순간 멈춘다 (뒤는 안 읽음)
        return None

    def update(self, new_tx: Transaction) -> bool:
        """같은 id의 거래를 새 내용으로 바꾼다. 성공하면 True, 없는 id면 False."""
        if self.get(new_tx.id) is None:
            return False
        rewrite_jsonl(
            self.path,
            (new_tx.to_dict() if tx.id == new_tx.id else tx.to_dict() for tx in self.iter_all()),
        )
        return True

    def delete(self, tx_id: str) -> bool:
        """id에 해당하는 거래를 지운다. 성공하면 True, 없는 id면 False."""
        if self.get(tx_id) is None:
            return False
        rewrite_jsonl(self.path, (tx.to_dict() for tx in self.iter_all() if tx.id != tx_id))
        return True

    def uses_category(self, name: str) -> bool:
        """이 카테고리를 쓰는 거래가 하나라도 있는지 (하나 찾으면 바로 멈춘다)."""
        return any(tx.category == name for tx in self.iter_all())


# ==================================================
# 📘 카테고리 공책
# ==================================================

class CategoryStore:
    """카테고리 공책(categories.jsonl)을 관리한다."""

    def __init__(self, data_dir: Path) -> None:
        self.path = data_dir / CATEGORIES_FILE

    def names(self) -> list[str]:
        """카테고리 이름 목록 (개수가 적어서 목록으로 돌려준다)."""
        return [Category.from_dict(data).name for data in read_jsonl(self.path)]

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
# 📙 예산 공책
# ==================================================

class BudgetStore:
    """예산 공책(budgets.jsonl)을 관리한다."""

    def __init__(self, data_dir: Path) -> None:
        self.path = data_dir / BUDGETS_FILE

    def get(self, month: str) -> Budget | None:
        for data in read_jsonl(self.path):
            if data.get("month") == month:
                return Budget.from_dict(data)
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
        for data in read_jsonl(self.path):
            yield RecurringRule.from_dict(data)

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