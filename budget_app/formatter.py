"""출력 모양을 만드는 함수 모음.

거래를 한 줄 또는 표 모양의 글자로 바꾼다. 화면 출력(print)은 cli.py 가 맡는다.
"""

import unicodedata
from typing import Sequence

from budget_app.models import Transaction

HEADERS: tuple[str, ...] = ("ID", "날짜", "타입", "카테고리", "금액", "메모", "태그")
AMOUNT_COLUMN = 4       # 금액은 왼쪽에서 5번째 칸 (0부터 세면 4)


def format_tags(tags: Sequence[str]) -> str:
    """['meal', 'friend'] 를 '#meal #friend' 로 바꾼다."""
    return " ".join(f"#{tag}" for tag in tags)


def format_transaction(tx: Transaction) -> str:
    """거래 한 건을 화면에 보여줄 한 줄로 만든다."""
    parts = [tx.id, tx.date, tx.type, tx.category, f"{tx.amount:,}원"]
    if tx.memo:
        parts.append(tx.memo)
    if tx.tags:
        parts.append(format_tags(tx.tags))
    return " | ".join(parts)


def display_width(text: str) -> int:
    """화면에서 차지하는 칸 수를 센다. 한글은 2칸, 영어와 숫자는 1칸이다."""
    return sum(2 if unicodedata.east_asian_width(char) in "WF" else 1 for char in text)


def pad(text: str, width: int, right: bool = False) -> str:
    """글자에 빈칸을 붙여 width 칸으로 맞춘다. right 가 True 면 오른쪽에 붙여 쓴다."""
    spaces = " " * (width - display_width(text))
    return spaces + text if right else text + spaces


def format_table(transactions: Sequence[Transaction]) -> str:
    """거래 여러 건을 칸이 맞는 표로 만든다."""
    rows = [HEADERS] + [
        (tx.id, tx.date, tx.type, tx.category, f"{tx.amount:,}원", tx.memo, format_tags(tx.tags))
        for tx in transactions
    ]
    widths = [max(display_width(cell) for cell in column) for column in zip(*rows)]
    lines = [
        " | ".join(
            pad(cell, width, right=(index == AMOUNT_COLUMN))
            for index, (cell, width) in enumerate(zip(row, widths))
        ).rstrip()
        for row in rows
    ]
    lines.insert(1, "-+-".join("-" * width for width in widths))
    return "\n".join(lines)