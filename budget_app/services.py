"""서비스 계층: 검증, 검색, 요약, 예산 같은 규칙을 처리한다.

cli.py 에서 요청을 받아 규칙을 확인하고, storage.py 에 읽기/쓰기를 맡긴다.
화면 출력(print)은 하지 않는다. 결과를 돌려주거나, 규칙에 어긋나면 오류를 던진다.
"""

import calendar
import heapq
import re
from collections import Counter
from dataclasses import dataclass, field, replace
from datetime import datetime
from pathlib import Path
from typing import Any, Iterator

from budget_app.errors import NotFoundError, ValidationError
from budget_app.models import TX_TYPES, Budget, MonthlySummary, RecurringRule, Transaction
from budget_app.storage import (
    ID_PREFIX,
    BudgetStore,
    CategoryStore,
    RecurringStore,
    TransactionRepository,
    read_csv,
    write_csv,
)

CATEGORY_NAME_PATTERN = r"[\w-]{1,20}"   # 글자/숫자/_/- 로 1~20자 (한글 가능, 띄어쓰기·쉼표 불가)


# ==================================================
# 입력 검사 함수 (add, update, import 에서 함께 쓴다)
# ==================================================

def parse_date(raw: str) -> str:
    """날짜를 검사하고 'YYYY-MM-DD' 모양으로 돌려준다."""
    text = raw.strip()
    try:
        return datetime.strptime(text, "%Y-%m-%d").date().isoformat()
    except ValueError:
        raise ValidationError(
            f"'{text}'은(는) 올바른 날짜가 아닙니다.",
            hint="YYYY-MM-DD 형식으로, 실제로 있는 날짜를 입력하세요. 예: 2024-01-25",
        ) from None


def parse_month(raw: str) -> str:
    """달을 검사하고 'YYYY-MM' 모양으로 돌려준다."""
    text = raw.strip()
    try:
        return datetime.strptime(text, "%Y-%m").strftime("%Y-%m")
    except ValueError:
        raise ValidationError(
            f"'{text}'은(는) 올바른 달이 아닙니다.",
            hint="YYYY-MM 형식으로 입력하세요. 예: 2024-01",
        ) from None


def parse_type(raw: str) -> str:
    """거래 타입이 income 또는 expense 인지 검사한다."""
    tx_type = raw.strip().lower()
    if tx_type not in TX_TYPES:
        raise ValidationError(
            f"'{tx_type}'은(는) 거래 타입으로 쓸 수 없습니다.",
            hint="income(수입) 또는 expense(지출) 중 하나를 입력하세요.",
        )
    return tx_type


def parse_amount(raw: str) -> int:
    """금액을 숫자로 바꾸고, 1 이상인지 검사한다. (3,000,000 처럼 쉼표가 있어도 된다)"""
    text = raw.strip().replace(",", "")
    try:
        amount = int(text)
    except ValueError:
        raise ValidationError(
            f"'{raw.strip()}'은(는) 금액으로 쓸 수 없습니다.",
            hint="숫자만 입력하세요. 예: 15000",
        ) from None
    if amount <= 0:
        raise ValidationError("금액은 1원 이상이어야 합니다.", hint="빼기 기호 없이 입력하세요. 예: 15000")
    return amount


def parse_day(raw: str) -> int:
    """매달 며칠인지 검사하고 숫자로 돌려준다. (1~31)"""
    text = raw.strip()
    if text.isascii() and text.isdigit() and 1 <= int(text) <= 31:
        return int(text)
    raise ValidationError(
        f"'{text}'은(는) 날짜로 쓸 수 없습니다.",
        hint="1부터 31 사이의 숫자만 입력하세요. 예: 25",
    )


def parse_memo(raw: str) -> str:
    """메모의 앞뒤 공백을 지운다. (비어 있어도 된다)"""
    return raw.strip()


def parse_tags(raw: str) -> list[str]:
    """'meal, friend' 를 ['meal', 'friend'] 로 나눈다. 빈 태그와 중복은 뺀다."""
    tags = [tag.strip().lower() for tag in raw.split(",")]
    return list(dict.fromkeys(tag for tag in tags if tag))


@dataclass
class SearchFilter:
    """검색 조건 모음. None 인 조건은 검사하지 않는다."""

    date_from: str | None = None
    date_to: str | None = None
    category: str | None = None
    tx_type: str | None = None
    keyword: str | None = None
    tag: str | None = None
    month: str | None = None

    def __post_init__(self) -> None:
        """시작 날짜가 끝 날짜보다 늦으면 오류를 낸다."""
        if self.date_from and self.date_to and self.date_from > self.date_to:
            raise ValidationError(
                f"시작 날짜({self.date_from})가 끝 날짜({self.date_to})보다 늦습니다.",
                hint="-from 에는 앞 날짜, -to 에는 뒤 날짜를 입력하세요.",
            )

    def matches(self, tx: Transaction) -> bool:
        """거래가 모든 조건에 맞으면 True."""
        if self.date_from is not None and tx.date < self.date_from:
            return False
        if self.date_to is not None and tx.date > self.date_to:
            return False
        if self.month is not None and tx.month != self.month:
            return False
        if self.category is not None and tx.category != self.category:
            return False
        if self.tx_type is not None and tx.type != self.tx_type:
            return False
        if self.keyword is not None and self.keyword.lower() not in tx.memo.lower():
            return False
        if self.tag is not None and self.tag not in tx.tags:
            return False
        return True


class CategoryService:
    """카테고리 추가/조회/삭제 규칙."""

    def __init__(
        self, categories: CategoryStore, transactions: TransactionRepository, rules: RecurringStore,
    ) -> None:
        self.categories = categories
        self.transactions = transactions
        self.rules = rules

    @classmethod
    def from_data_dir(cls, data_dir: Path) -> "CategoryService":
        """데이터 폴더 경로만 주면 필요한 저장소를 연결해서 만들어 준다."""
        return cls(CategoryStore(data_dir), TransactionRepository(data_dir), RecurringStore(data_dir))

    # ---------- 조회 ----------

    def list_with_usage(self) -> list[tuple[str, int]]:
        """[(카테고리, 사용 건수), ...] 거래 파일은 한 번만 훑는다 (스트리밍)."""
        usage = Counter(tx.category for tx in self.transactions.iter_all())
        return [(name, usage[name]) for name in self.categories.names()]

    # ---------- 검증 ----------

    def normalize(self, raw: str) -> str:
        """앞뒤 공백을 지우고 소문자로 통일한 뒤, 이름 규칙을 검사한다."""
        name = raw.strip().lower()
        if not name:
            raise ValidationError("카테고리 이름이 비어 있습니다.", hint="예: food, cafe, 교통")
        if not re.fullmatch(CATEGORY_NAME_PATTERN, name):
            raise ValidationError(
                f"'{name}'은(는) 카테고리 이름으로 쓸 수 없습니다.",
                hint="글자, 숫자, _, - 만 써서 1~20자로 입력하세요. (띄어쓰기, 쉼표 불가)",
            )
        return name

    def validate_new_name(self, raw: str) -> str:
        """새로 추가할 이름이 규칙에 맞고, 아직 없는 이름인지 확인한다."""
        name = self.normalize(raw)
        if self.categories.exists(name):
            raise ValidationError(
                f"'{name}' 카테고리는 이미 있습니다.",
                hint="category list 로 목록을 확인하세요.",
            )
        return name

    # ---------- 변경 ----------

    def add(self, raw: str) -> str:
        """카테고리를 추가하고, 실제 저장된 이름을 돌려준다."""
        name = self.validate_new_name(raw)
        self.categories.add(name)
        return name

    def remove(self, raw: str) -> str:
        """카테고리를 삭제한다. 사용 중이거나 마지막 하나면 막는다."""
        name = self.normalize(raw)
        names = self.categories.names()
        if name not in names:
            raise NotFoundError(
                f"'{name}' 카테고리는 없습니다.",
                hint="category list 로 목록을 확인하세요.",
            )
        used = sum(1 for tx in self.transactions.iter_all() if tx.category == name)
        if used:
            raise ValidationError(
                f"'{name}' 카테고리를 사용하는 거래가 {used}건 있어서 삭제할 수 없습니다.",
                hint="update -id <id> -category <다른 카테고리> 로 바꾼 뒤 다시 삭제하세요.",
            )
        rule_ids = [rule.id for rule in self.rules.iter_all() if rule.category == name]
        if rule_ids:
            raise ValidationError(
                f"'{name}' 카테고리를 사용하는 반복 내역이 있어서 삭제할 수 없습니다: {', '.join(rule_ids)}",
                hint=f"recurring remove -id {rule_ids[0]} 로 반복 내역을 먼저 삭제하세요.",
            )
        if len(names) == 1:
            raise ValidationError(
                "마지막 남은 카테고리는 삭제할 수 없습니다.",
                hint="category add 로 다른 카테고리를 먼저 추가하세요.",
            )
        self.categories.remove(name)
        return name


class TransactionService:
    """거래 추가/조회/검색/수정/삭제 규칙."""

    def __init__(self, transactions: TransactionRepository, categories: CategoryService) -> None:
        self.transactions = transactions
        self.categories = categories

    @classmethod
    def from_data_dir(cls, data_dir: Path) -> "TransactionService":
        """데이터 폴더 경로만 주면 필요한 저장소를 연결해서 만들어 준다."""
        return cls(TransactionRepository(data_dir), CategoryService.from_data_dir(data_dir))

    def category_names(self) -> list[str]:
        """등록된 카테고리 이름 목록."""
        return self.categories.categories.names()

    def parse_category(self, raw: str) -> str:
        """등록된 카테고리인지 검사하고, 정리된 이름을 돌려준다."""
        name = self.categories.normalize(raw)
        names = self.category_names()
        if name not in names:
            raise ValidationError(
                f"'{name}' 카테고리는 없습니다.",
                hint="등록된 카테고리: " + ", ".join(names),
            )
        return name

    def add(
        self, date: str, tx_type: str, category: str, amount: int, memo: str, tags: list[str],
    ) -> Transaction:
        """새 id를 붙여 거래를 저장하고, 저장한 거래를 돌려준다."""
        tx = Transaction(
            id=self.transactions.next_id(),
            type=tx_type,
            date=date,
            amount=amount,
            category=category,
            memo=memo,
            tags=tags,
        )
        self.transactions.add(tx)
        return tx

    def latest(self, limit: int) -> list[Transaction]:
        """최신 날짜부터 limit개를 돌려준다. 날짜가 같으면 나중에 넣은 거래가 먼저 나온다."""
        if limit <= 0:
            raise ValidationError("보여줄 개수는 1 이상이어야 합니다.", hint="예: list -limit 5")
        return heapq.nlargest(limit, self.transactions.iter_all(), key=lambda tx: (tx.date, tx.id))

    def iter_matching(self, condition: SearchFilter) -> Iterator[Transaction]:
        """조건에 맞는 거래만 하나씩 내어준다 (제너레이터).

        달(month)이 정해져 있으면 다른 달의 줄은 해석하지 않고 빨리 넘어간다.
        """
        source = (self.transactions.iter_month(condition.month) if condition.month
                  else self.transactions.iter_all())
        for tx in source:
            if condition.matches(tx):
                yield tx

    def search(self, condition: SearchFilter) -> list[Transaction]:
        """조건에 맞는 거래를 최신순으로 돌려준다."""
        return sorted(self.iter_matching(condition), key=lambda tx: (tx.date, tx.id), reverse=True)

    def find(self, raw_id: str) -> Transaction:
        """id로 거래를 찾는다. 없으면 오류를 낸다. (tx-000001 처럼 소문자로 써도 된다)"""
        tx_id = raw_id.strip().upper()
        tx = self.transactions.get(tx_id)
        if tx is None:
            raise NotFoundError(
                f"'{tx_id}' 거래는 없는 데이터입니다.",
                hint="list 로 거래 id를 확인하세요. 예: TX-000001",
            )
        return tx

    def update(self, raw_id: str, changes: dict[str, Any]) -> Transaction:
        """거래에서 changes에 있는 항목만 바꾸고, 바뀐 거래를 돌려준다."""
        if not changes:
            raise ValidationError(
                "바꿀 항목이 없습니다.",
                hint="예: update -id TX-000001 -memo 점심",
            )
        new_tx = replace(self.find(raw_id), **changes)
        self.transactions.update(new_tx)
        return new_tx

    def delete(self, raw_id: str) -> Transaction:
        """거래를 삭제하고, 삭제한 거래를 돌려준다."""
        tx = self.find(raw_id)
        self.transactions.delete(tx.id)
        return tx


class BudgetService:
    """월 예산 저장/조회와 월별 요약 규칙."""

    def __init__(self, budgets: BudgetStore, transactions: TransactionRepository) -> None:
        self.budgets = budgets
        self.transactions = transactions

    @classmethod
    def from_data_dir(cls, data_dir: Path) -> "BudgetService":
        """데이터 폴더 경로만 주면 필요한 저장소를 연결해서 만들어 준다."""
        return cls(BudgetStore(data_dir), TransactionRepository(data_dir))

    def set(self, month: str, amount: int) -> Budget:
        """한 달 예산을 저장한다. 이미 있으면 새 금액으로 바꾼다."""
        budget = Budget(month=month, amount=amount)
        self.budgets.set(budget)
        return budget

    def get(self, month: str) -> Budget:
        """한 달 예산을 찾는다. 없으면 오류를 낸다."""
        budget = self.budgets.get(month)
        if budget is None:
            raise NotFoundError(
                f"{month} 예산이 없습니다.",
                hint=f"예: budget set -month {month} -amount 500000",
            )
        return budget

    def summarize(self, month: str, top: int) -> MonthlySummary:
        """거래를 한 건씩 읽으며 한 달의 수입, 지출, 지출 TOP N을 계산한다."""
        if top <= 0:
            raise ValidationError("TOP 개수는 1 이상이어야 합니다.", hint="예: summary -month 2024-01 -top 3")

        total_income = 0
        total_expense = 0
        by_category: Counter[str] = Counter()
        for tx in self.transactions.iter_month(month):
            if tx.type == "income":
                total_income += tx.amount
            else:
                total_expense += tx.amount
                by_category[tx.category] += tx.amount

        budget = self.budgets.get(month)
        return MonthlySummary(
            month=month,
            total_income=total_income,
            total_expense=total_expense,
            top_categories=by_category.most_common(top),
            budget=budget.amount if budget else None,
        )


@dataclass
class ImportResult:
    """한꺼번에 등록한 결과: 등록한 건수와, 건너뛴 이유 목록. (import, recurring 에서 쓴다)"""

    imported: int = 0
    skipped: list[str] = field(default_factory=list)


class CsvService:
    """CSV 가져오기/내보내기 규칙."""

    def __init__(self, transactions: TransactionService) -> None:
        self.transactions = transactions

    @classmethod
    def from_data_dir(cls, data_dir: Path) -> "CsvService":
        """데이터 폴더 경로만 주면 필요한 서비스를 연결해서 만들어 준다."""
        return cls(TransactionService.from_data_dir(data_dir))

    def export(self, path: Path, condition: SearchFilter) -> int:
        """조건에 맞는 거래를 CSV로 저장하고, 건수를 돌려준다."""
        if condition.month is None and condition.date_from is None and condition.date_to is None:
            raise ValidationError(
                "내보낼 달이나 기간을 정해야 합니다.",
                hint="예: export -out export.csv -month 2024-01",
            )
        if path.suffix.lower() != ".csv":
            raise ValidationError(
                f"'{path.name}'은(는) CSV 파일 이름이 아닙니다.",
                hint="파일 이름을 .csv 로 끝내세요. 예: export.csv",
            )
        return write_csv(path, self.transactions.iter_matching(condition))

    def import_from(self, path: Path) -> ImportResult:
        """CSV의 거래를 등록한다. 규칙에 어긋난 줄은 건너뛰고 이유를 남긴다."""
        result = ImportResult()
        self.transactions.transactions.add_many(self._valid_rows(path, result))
        return result

    def _valid_rows(self, path: Path, result: ImportResult) -> Iterator[Transaction]:
        """CSV를 한 줄씩 검사해서, 올바른 줄만 거래로 만들어 내어준다 (제너레이터)."""
        next_number = int(self.transactions.transactions.next_id().removeprefix(ID_PREFIX))
        for line_no, row in read_csv(path):
            try:
                tx = Transaction(
                    id=f"{ID_PREFIX}{next_number:06d}",
                    type=parse_type(row["type"]),
                    date=parse_date(row["date"]),
                    amount=parse_amount(row["amount"]),
                    category=self.transactions.parse_category(row["category"]),
                    memo=parse_memo(row["memo"]),
                    tags=parse_tags(row["tags"]),
                )
            except ValidationError as error:
                result.skipped.append(f"{line_no}번째 줄: {error.message}")
                continue
            yield tx
            next_number += 1
            result.imported += 1


class RecurringService:
    """반복 내역 등록/조회/삭제와, 한 달 거래 자동 생성 규칙."""

    def __init__(self, rules: RecurringStore, transactions: TransactionService) -> None:
        self.rules = rules
        self.transactions = transactions

    @classmethod
    def from_data_dir(cls, data_dir: Path) -> "RecurringService":
        """데이터 폴더 경로만 주면 필요한 저장소를 연결해서 만들어 준다."""
        return cls(RecurringStore(data_dir), TransactionService.from_data_dir(data_dir))

    def add(self, tx_type: str, day: int, category: str, amount: int, memo: str) -> RecurringRule:
        """새 id를 붙여 반복 규칙을 저장한다."""
        rule = RecurringRule(
            id=self.rules.next_id(), type=tx_type, day=day, amount=amount, category=category, memo=memo,
        )
        self.rules.add(rule)
        return rule

    def list_all(self) -> list[RecurringRule]:
        """등록된 반복 규칙 목록 (개수가 적어서 목록으로 돌려준다)."""
        return list(self.rules.iter_all())

    def remove(self, raw_id: str) -> str:
        """반복 규칙을 삭제한다. 이미 만들어진 거래는 그대로 둔다."""
        rule_id = raw_id.strip().upper()
        if all(rule.id != rule_id for rule in self.rules.iter_all()):
            raise NotFoundError(
                f"'{rule_id}' 반복 내역은 없는 데이터입니다.",
                hint="recurring list 로 id를 확인하세요. 예: RC-001",
            )
        self.rules.remove(rule_id)
        return rule_id

    def apply(self, month: str) -> ImportResult:
        """반복 규칙으로 한 달 거래를 만든다. 이미 만든 달이면 건너뛴다."""
        rules = self.list_all()
        if not rules:
            raise NotFoundError("등록된 반복 내역이 없습니다.", hint="recurring add 로 먼저 등록하세요.")

        result = ImportResult()
        new_transactions: list[Transaction] = []
        next_number = int(self.transactions.transactions.next_id().removeprefix(ID_PREFIX))
        year, month_number = map(int, month.split("-"))
        last_day = calendar.monthrange(year, month_number)[1]      # 그 달의 마지막 날 (28~31)

        for rule in rules:
            if month in rule.applied:
                result.skipped.append(f"{rule.id}: {month} 거래를 이미 만들었습니다.")
                continue
            try:
                category = self.transactions.parse_category(rule.category)
            except ValidationError as error:
                result.skipped.append(f"{rule.id}: {error.message}")
                continue
            new_transactions.append(Transaction(
                id=f"{ID_PREFIX}{next_number:06d}",
                type=rule.type,
                date=f"{month}-{min(rule.day, last_day):02d}",     # 31일이 없는 달은 마지막 날로
                amount=rule.amount,
                category=category,
                memo=rule.memo,
            ))
            rule.applied.append(month)
            next_number += 1

        if new_transactions:
            self.transactions.transactions.add_many(new_transactions)
            self.rules.replace_all(rules)
        result.imported = len(new_transactions)
        return result
