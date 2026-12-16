"""서비스 계층 (주방): 검증, 검색, 요약, 예산 같은 규칙을 처리한다.

홀(cli.py)에서 요청을 받아 규칙을 확인하고, 창고(storage.py)에 읽기/쓰기를 맡긴다.
화면 출력(print)은 하지 않는다. 결과를 돌려주거나, 규칙에 어긋나면 오류를 던진다.
"""

import re
from collections import Counter
from pathlib import Path

from budget_app.errors import NotFoundError, ValidationError
from budget_app.storage import CategoryStore, TransactionRepository

CATEGORY_NAME_PATTERN = r"[\w-]{1,20}"   # 글자/숫자/_/- 로 1~20자 (한글 가능, 띄어쓰기·쉼표 불가)


class CategoryService:
    """카테고리 추가/조회/삭제 규칙."""

    def __init__(self, categories: CategoryStore, transactions: TransactionRepository) -> None:
        self.categories = categories
        self.transactions = transactions

    @classmethod
    def from_data_dir(cls, data_dir: Path) -> "CategoryService":
        """데이터 폴더 경로만 주면 필요한 창고를 연결해서 만들어 준다."""
        return cls(CategoryStore(data_dir), TransactionRepository(data_dir))

    # ---------- 조회 ----------

    def list_with_usage(self) -> list[tuple[str, int]]:
        """[(카테고리, 사용 건수), ...] 거래 공책은 한 번만 훑는다 (스트리밍)."""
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
        if len(names) == 1:
            raise ValidationError(
                "마지막 남은 카테고리는 삭제할 수 없습니다.",
                hint="category add 로 다른 카테고리를 먼저 추가하세요.",
            )
        self.categories.remove(name)
        return name