"""모델 계층 (레시피 카드): 거래, 예산, 카테고리 데이터의 모양을 정의한다.

여기에는 '데이터가 어떻게 생겼는지'만 둔다.
검증 규칙은 services.py, 파일 읽기/쓰기는 storage.py가 맡는다.
"""

from dataclasses import asdict, dataclass, field
from typing import Any, Literal

# 거래 타입은 이 두 가지만 허용한다.
TxType = Literal["income", "expense"]
TX_TYPES: tuple[str, ...] = ("income", "expense")


@dataclass
class Transaction:
    """거래 한 건 (돈이 들어오거나 나간 기록)."""

    id: str                 # 예: "TX-000012" (유일한 번호)
    type: TxType            # "income"(수입) 또는 "expense"(지출)
    date: str               # "YYYY-MM-DD"
    amount: int             # 양수 정수 (원)
    category: str           # 예: "food"
    memo: str = ""          # 선택
    tags: list[str] = field(default_factory=list)   # 선택, 예: ["meal", "friend"]

    @property
    def month(self) -> str:
        """날짜에서 'YYYY-MM' 부분만 꺼낸다. (월별 요약에 사용)"""
        return self.date[:7]

    def to_dict(self) -> dict[str, Any]:
        """카드 → 딕셔너리 (파일에 한 줄로 저장할 때 사용)"""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Transaction":
        """딕셔너리 → 카드 (파일에서 한 줄 읽어 올 때 사용)"""
        return cls(
            id=str(data["id"]),
            type=data["type"],
            date=str(data["date"]),
            amount=int(data["amount"]),
            category=str(data["category"]),
            memo=str(data.get("memo", "")),
            tags=list(data.get("tags", [])),
        )


@dataclass
class Budget:
    """한 달 예산."""

    month: str              # "YYYY-MM"
    amount: int             # 양수 정수 (원)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Budget":
        return cls(month=str(data["month"]), amount=int(data["amount"]))


@dataclass
class Category:
    """카테고리 하나 (예: food, transport)."""

    name: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Category":
        return cls(name=str(data["name"]))


@dataclass
class MonthlySummary:
    """월별 요약 결과 (summary 명령이 화면에 보여줄 내용)."""

    month: str
    total_income: int
    total_expense: int
    top_categories: list[tuple[str, int]]     # [("rent", 150000), ("food", 45000), ...]
    budget: int | None = None                 # 예산이 없으면 None

    @property
    def balance(self) -> int:
        """잔액 = 총수입 - 총지출"""
        return self.total_income - self.total_expense

    @property
    def budget_usage(self) -> float | None:
        """예산 사용률(%). 예산이 없으면 None"""
        if not self.budget:
            return None
        return self.total_expense / self.budget * 100

    @property
    def is_over_budget(self) -> bool:
        """지출이 예산을 넘었는지"""
        return self.budget is not None and self.total_expense > self.budget


@dataclass
class RecurringRule:
    """매달 반복되는 거래 규칙 (예: 매달 25일 월급)."""

    id: str                 # 예: "RC-001"
    type: TxType            # "income"(수입) 또는 "expense"(지출)
    day: int                # 매달 며칠 (1~31)
    amount: int             # 양수 정수 (원)
    category: str           # 예: "salary"
    memo: str = ""          # 선택
    applied: list[str] = field(default_factory=list)   # 이미 거래를 만든 달, 예: ["2024-04"]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "RecurringRule":
        return cls(
            id=str(data["id"]),
            type=data["type"],
            day=int(data["day"]),
            amount=int(data["amount"]),
            category=str(data["category"]),
            memo=str(data.get("memo", "")),
            applied=list(data.get("applied", [])),
        )