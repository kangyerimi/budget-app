"""CLI 계층: 명령어 입력과 결과 출력.

사용자가 입력한 명령어를 해석하고 결과를 화면에 보여준다.
실제 계산과 규칙은 services.py 에 맡긴다.
"""

import argparse
import logging
import sys
from datetime import date
from pathlib import Path
from typing import Callable, NoReturn, Sequence, TypeVar

from budget_app.decorators import handle_errors, log_command, timed
from budget_app.errors import StorageError, ValidationError
from budget_app.formatter import format_table, format_transaction
from budget_app.models import MonthlySummary
from budget_app.services import (
    BudgetService,
    CategoryService,
    CsvService,
    RecurringService,
    SearchFilter,
    TransactionService,
    parse_amount,
    parse_date,
    parse_day,
    parse_memo,
    parse_month,
    parse_tags,
    parse_type,
)
from budget_app.storage import create_backup, prepare_data_dir

T = TypeVar("T")

DEFAULT_DATA_DIR = "./data"
DEFAULT_LIMIT = 10
DEFAULT_TOP = 3
LOG_FILE = "app.log"


class KoreanArgumentParser(argparse.ArgumentParser):
    """명령어 입력 오류를 '[오류] / [힌트]' 형식으로 보여주는 명령어 해석기."""

    def error(self, message: str) -> NoReturn:
        print(f"[오류] 명령어 입력이 올바르지 않습니다: {message}", file=sys.stderr)
        print(f"[힌트] '{self.prog} -help' 로 사용 방법을 확인하세요.", file=sys.stderr)
        sys.exit(2)


def _new_parser(parent, name: str, help_text: str) -> argparse.ArgumentParser:
    """하위 명령을 하나 만들고, 과제 규칙대로 -help 옵션을 붙인다."""
    parser = parent.add_parser(name, help=help_text, description=help_text, add_help=False)
    parser.add_argument("-help", action="help", help="이 명령의 사용 방법을 보여줍니다.")
    return parser


def build_parser() -> argparse.ArgumentParser:
    """모든 명령어와 옵션을 등록한 명령어 해석기를 만든다."""
    parser = KoreanArgumentParser(
        prog="python -m budget_app",
        description="콘솔 용돈 기입장: 수입과 지출을 기록하고 월별로 정리합니다.",
        add_help=False,
    )
    parser.add_argument("-help", action="help", help="사용 방법을 보여줍니다.")
    parser.add_argument(
        "-data-dir", dest="data_dir", default=DEFAULT_DATA_DIR,
        help=f"데이터 저장 폴더 (기본: {DEFAULT_DATA_DIR})",
    )
    parser.add_argument("-verbose", action="store_true", help="실행 로그와 실행 시간을 화면에도 보여줍니다.")

    commands = parser.add_subparsers(dest="command", metavar="<command>", title="명령어")

    # add: 거래 추가 (대화형)
    _new_parser(commands, "add", "거래를 대화형으로 추가합니다.")

    # list: 목록
    p = _new_parser(commands, "list", "거래 목록을 최신순으로 보여줍니다.")
    p.add_argument("-limit", type=int, default=DEFAULT_LIMIT, help=f"보여줄 개수 (기본: {DEFAULT_LIMIT})")

    # search: 검색
    p = _new_parser(commands, "search", "조건에 맞는 거래를 최신순으로 찾습니다.")
    p.add_argument("-from", dest="date_from", metavar="YYYY-MM-DD", help="시작 날짜")
    p.add_argument("-to", dest="date_to", metavar="YYYY-MM-DD", help="끝 날짜")
    p.add_argument("-category", help="카테고리")
    p.add_argument("-type", dest="tx_type", help="income 또는 expense")
    p.add_argument("-q", dest="keyword", help="메모에 들어간 단어")
    p.add_argument("-tag", help="태그")

    # summary: 월별 요약
    p = _new_parser(commands, "summary", "한 달의 수입/지출/잔액과 지출 TOP N을 보여줍니다.")
    p.add_argument("-month", required=True, metavar="YYYY-MM", help="정리할 달")
    p.add_argument("-top", type=int, default=DEFAULT_TOP, help=f"지출 TOP 개수 (기본: {DEFAULT_TOP})")

    # budget: 예산 (set / show)
    p = _new_parser(commands, "budget", "월 예산을 설정하거나 확인합니다.")
    budget_cmds = p.add_subparsers(dest="action", metavar="<action>", title="동작")
    b = _new_parser(budget_cmds, "set", "월 예산을 저장합니다.")
    b.add_argument("-month", required=True, metavar="YYYY-MM", help="예산을 정할 달")
    b.add_argument("-amount", required=True, help="예산 금액 (양수)")
    b = _new_parser(budget_cmds, "show", "월 예산을 확인합니다.")
    b.add_argument("-month", required=True, metavar="YYYY-MM", help="확인할 달")

    # category: 카테고리 (add / list / remove)
    p = _new_parser(commands, "category", "카테고리를 추가/조회/삭제합니다.")
    cat_cmds = p.add_subparsers(dest="action", metavar="<action>", title="동작")
    c = _new_parser(cat_cmds, "add", "카테고리를 추가합니다.")
    c.add_argument("-name", help="카테고리 이름 (없으면 물어봅니다)")
    _new_parser(cat_cmds, "list", "카테고리 목록을 보여줍니다.")
    c = _new_parser(cat_cmds, "remove", "카테고리를 삭제합니다.")
    c.add_argument("-name", help="삭제할 카테고리 (없으면 물어봅니다)")

    # update: 수정 (옵션 방식으로 고정)
    p = _new_parser(commands, "update", "거래를 수정합니다 (바꿀 항목만 옵션으로 지정).")
    p.add_argument("-id", dest="tx_id", required=True, help="수정할 거래 id (예: TX-000012)")
    p.add_argument("-date", metavar="YYYY-MM-DD", help="새 날짜")
    p.add_argument("-type", dest="tx_type", help="새 타입 (income 또는 expense)")
    p.add_argument("-category", help="새 카테고리")
    p.add_argument("-amount", help="새 금액 (양수)")
    p.add_argument("-memo", help="새 메모")
    p.add_argument("-tags", help="새 태그 (쉼표로 구분)")

    # delete: 삭제
    p = _new_parser(commands, "delete", "거래를 삭제합니다.")
    p.add_argument("-id", dest="tx_id", required=True, help="삭제할 거래 id")

    # import: CSV 가져오기
    p = _new_parser(commands, "import", "CSV 파일의 거래를 한꺼번에 등록합니다.")
    p.add_argument("-from", dest="src", required=True, metavar="CSV", help="가져올 CSV 파일")

    # export: CSV 내보내기
    p = _new_parser(commands, "export", "조건에 맞는 거래를 CSV로 저장합니다.")
    p.add_argument("-out", required=True, metavar="CSV", help="저장할 CSV 파일")
    p.add_argument("-month", metavar="YYYY-MM", help="내보낼 달")
    p.add_argument("-from", dest="date_from", metavar="YYYY-MM-DD", help="시작 날짜")
    p.add_argument("-to", dest="date_to", metavar="YYYY-MM-DD", help="끝 날짜")

    # backup: 백업 (보너스)
    _new_parser(commands, "backup", "저장 파일을 모두 백업 파일 하나로 묶습니다.")

    # recurring: 반복 내역 (보너스)
    p = _new_parser(commands, "recurring", "매달 반복되는 거래를 등록하고 자동으로 만듭니다.")
    rec_cmds = p.add_subparsers(dest="action", metavar="<action>", title="동작")
    _new_parser(rec_cmds, "add", "반복 내역을 대화형으로 등록합니다.")
    _new_parser(rec_cmds, "list", "등록된 반복 내역을 보여줍니다.")
    c = _new_parser(rec_cmds, "remove", "반복 내역을 삭제합니다.")
    c.add_argument("-id", dest="rule_id", required=True, help="삭제할 반복 내역 id (예: RC-001)")
    c = _new_parser(rec_cmds, "apply", "반복 내역으로 한 달 거래를 만듭니다.")
    c.add_argument("-month", required=True, metavar="YYYY-MM", help="거래를 만들 달")

    return parser


def setup_logging(data_dir: Path, verbose: bool) -> None:
    """로그를 data/app.log 에 남기고, -verbose 면 화면에도 보여준다."""
    logger = logging.getLogger("budget_app")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()

    try:
        file_handler = logging.FileHandler(data_dir / LOG_FILE, encoding="utf-8")
    except OSError as error:
        raise StorageError(
            f"실행 기록 파일을 열 수 없습니다: {data_dir / LOG_FILE} ({error.strerror})",
            hint="-data-dir 로 쓰기 권한이 있는 다른 폴더를 지정해 보세요.",
        ) from None
    file_handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
    logger.addHandler(file_handler)

    if verbose:
        screen_handler = logging.StreamHandler(sys.stderr)
        screen_handler.setFormatter(logging.Formatter("[로그] %(message)s"))
        logger.addHandler(screen_handler)


# ==================================================
# 대화형 입력 도우미
# ==================================================

def ask_until_valid(prompt: str, convert: Callable[[str], T]) -> T:
    """입력을 받아 검사한다. 틀리면 [오류]/[힌트]를 보여주고 다시 묻는다 (재입력 요구)."""
    while True:
        raw = input(prompt)
        try:
            return convert(raw)
        except ValidationError as error:
            print(f"[오류] {error.message}")
            if error.hint:
                print(f"[힌트] {error.hint}")


# ==================================================
# add
# ==================================================

@log_command
@timed
def cmd_add(args: argparse.Namespace) -> int:
    service = TransactionService.from_data_dir(Path(args.data_dir))
    today = date.today().isoformat()

    tx_date = ask_until_valid(f"날짜 (YYYY-MM-DD, 엔터 = {today}): ", lambda raw: parse_date(raw.strip() or today))
    tx_type = ask_until_valid("타입 (income/expense): ", parse_type)
    print("등록된 카테고리: " + ", ".join(service.category_names()))
    category = ask_until_valid("카테고리: ", service.parse_category)
    amount = ask_until_valid("금액 (원): ", parse_amount)
    memo = ask_until_valid("메모 (없으면 엔터): ", parse_memo)
    tags = ask_until_valid("태그 (쉼표로 구분, 없으면 엔터): ", parse_tags)

    tx = service.add(tx_date, tx_type, category, amount, memo, tags)
    print(f"[저장 완료] id={tx.id}")
    return 0


# ==================================================
# list
# ==================================================

@log_command
@timed
def cmd_list(args: argparse.Namespace) -> int:
    service = TransactionService.from_data_dir(Path(args.data_dir))
    transactions = service.latest(args.limit)
    if not transactions:
        print("[안내] 저장된 거래가 없습니다. add 로 거래를 추가하세요.")
        return 0
    print(format_table(transactions))
    return 0


# ==================================================
# search
# ==================================================

def convert_option(raw: str | None, convert: Callable[[str], T]) -> T | None:
    """옵션을 썼으면 검사해서 돌려주고, 안 썼으면 None 을 돌려준다."""
    return None if raw is None else convert(raw)


@log_command
@timed
def cmd_search(args: argparse.Namespace) -> int:
    service = TransactionService.from_data_dir(Path(args.data_dir))
    condition = SearchFilter(
        date_from=convert_option(args.date_from, parse_date),
        date_to=convert_option(args.date_to, parse_date),
        category=convert_option(args.category, service.parse_category),
        tx_type=convert_option(args.tx_type, parse_type),
        keyword=convert_option(args.keyword, str.strip),
        tag=convert_option(args.tag, lambda raw: raw.strip().lower()),
    )
    transactions = service.search(condition)
    if not transactions:
        print("[안내] 조건에 맞는 거래가 없습니다.")
        return 0
    print(format_table(transactions))
    print(f"[검색 완료] {len(transactions)}건")
    return 0


# ==================================================
# update / delete
# ==================================================

@log_command
@timed
def cmd_update(args: argparse.Namespace) -> int:
    service = TransactionService.from_data_dir(Path(args.data_dir))

    # 옵션으로 받은 항목만 검사해서 모은다. (안 쓴 옵션은 None 이라서 건너뛴다)
    options = [
        ("date", args.date, parse_date),
        ("type", args.tx_type, parse_type),
        ("category", args.category, service.parse_category),
        ("amount", args.amount, parse_amount),
        ("memo", args.memo, parse_memo),
        ("tags", args.tags, parse_tags),
    ]
    changes = {name: convert(raw) for name, raw, convert in options if raw is not None}

    tx = service.update(args.tx_id, changes)
    print(f"[수정 완료] {format_transaction(tx)}")
    return 0


@log_command
@timed
def cmd_delete(args: argparse.Namespace) -> int:
    service = TransactionService.from_data_dir(Path(args.data_dir))
    tx = service.delete(args.tx_id)
    print(f"[삭제 완료] {format_transaction(tx)}")
    return 0


# ==================================================
# budget / summary
# ==================================================

@log_command
@timed
def cmd_budget(args: argparse.Namespace) -> int:
    service = BudgetService.from_data_dir(Path(args.data_dir))

    if args.action == "set":
        budget = service.set(parse_month(args.month), parse_amount(args.amount))
        print(f"[저장 완료] {budget.month} 예산 {budget.amount:,}원")

    elif args.action == "show":
        budget = service.get(parse_month(args.month))
        print(f"{budget.month} 예산: {budget.amount:,}원")

    else:
        raise ValidationError(
            "budget 다음에 set / show 중 하나를 입력하세요.",
            hint="python -m budget_app budget -help",
        )
    return 0


def print_budget_usage(summary: MonthlySummary) -> None:
    """예산이 있으면 사용률을 보여주고, 예산을 넘었으면 경고한다."""
    if summary.budget is None:
        return
    print(f"예산: {summary.budget:,}원 (사용률 {summary.budget_usage:.1f}%)")
    if summary.is_over_budget:
        print(f"[경고] 예산을 {summary.total_expense - summary.budget:,}원 넘었습니다.")


@log_command
@timed
def cmd_summary(args: argparse.Namespace) -> int:
    service = BudgetService.from_data_dir(Path(args.data_dir))
    summary = service.summarize(parse_month(args.month), args.top)

    if summary.total_income == 0 and summary.total_expense == 0:
        print(f"[안내] {summary.month} 데이터 없음")
        print_budget_usage(summary)
        return 0

    print(f"[{summary.month} 요약]")
    print(f"총 수입: {summary.total_income:,}원")
    print(f"총 지출: {summary.total_expense:,}원")
    print(f"잔액: {summary.balance:,}원")
    print_budget_usage(summary)

    if summary.top_categories:
        print(f"\n지출 TOP {args.top}")
        for rank, (name, amount) in enumerate(summary.top_categories, start=1):
            print(f"{rank}) {name} {amount:,}원")
    return 0


# ==================================================
# import / export
# ==================================================

@log_command
@timed
def cmd_import(args: argparse.Namespace) -> int:
    service = CsvService.from_data_dir(Path(args.data_dir))
    result = service.import_from(Path(args.src))
    for reason in result.skipped:
        print(f"[건너뜀] {reason}")
    print(f"[완료] imported={result.imported}, skipped={len(result.skipped)}")
    return 0


@log_command
@timed
def cmd_export(args: argparse.Namespace) -> int:
    service = CsvService.from_data_dir(Path(args.data_dir))
    condition = SearchFilter(
        month=convert_option(args.month, parse_month),
        date_from=convert_option(args.date_from, parse_date),
        date_to=convert_option(args.date_to, parse_date),
    )
    count = service.export(Path(args.out), condition)
    print(f"[완료] {args.out} ({count} records)")
    return 0


# ==================================================
# backup
# ==================================================

@log_command
@timed
def cmd_backup(args: argparse.Namespace) -> int:
    path = create_backup(Path(args.data_dir))
    print(f"[백업 완료] {path}")
    return 0


# ==================================================
# recurring
# ==================================================

@log_command
@timed
def cmd_recurring(args: argparse.Namespace) -> int:
    service = RecurringService.from_data_dir(Path(args.data_dir))

    if args.action == "add":
        tx_type = ask_until_valid("타입 (income/expense): ", parse_type)
        day = ask_until_valid("매달 며칠 (1~31): ", parse_day)
        print("등록된 카테고리: " + ", ".join(service.transactions.category_names()))
        category = ask_until_valid("카테고리: ", service.transactions.parse_category)
        amount = ask_until_valid("금액 (원): ", parse_amount)
        memo = ask_until_valid("메모 (없으면 엔터): ", parse_memo)
        rule = service.add(tx_type, day, category, amount, memo)
        print(f"[저장 완료] id={rule.id}")

    elif args.action == "list":
        rules = service.list_all()
        if not rules:
            print("[안내] 등록된 반복 내역이 없습니다. recurring add 로 등록하세요.")
        for rule in rules:
            parts = [rule.id, f"매달 {rule.day}일", rule.type, rule.category, f"{rule.amount:,}원"]
            print(" | ".join(parts + ([rule.memo] if rule.memo else [])))

    elif args.action == "remove":
        print(f"[삭제 완료] id={service.remove(args.rule_id)}")

    elif args.action == "apply":
        month = parse_month(args.month)
        result = service.apply(month)
        for reason in result.skipped:
            print(f"[건너뜀] {reason}")
        print(f"[완료] {month} created={result.imported}, skipped={len(result.skipped)}")

    else:
        raise ValidationError(
            "recurring 다음에 add / list / remove / apply 중 하나를 입력하세요.",
            hint="python -m budget_app recurring -help",
        )
    return 0


# ==================================================
# category
# ==================================================

@log_command
@timed
def cmd_category(args: argparse.Namespace) -> int:
    service = CategoryService.from_data_dir(Path(args.data_dir))

    if args.action == "list":
        for name, used in service.list_with_usage():
            print(f"- {name} (사용 {used}건)")

    elif args.action == "add":
        if args.name is not None:                       # 옵션으로 받은 경우: 틀리면 바로 오류
            name = service.add(args.name)
        else:                                            # 대화형: 틀리면 다시 묻기
            raw = ask_until_valid("카테고리명: ", service.validate_new_name)
            name = service.add(raw)
        print(f"[저장 완료] category={name}")

    elif args.action == "remove":
        raw = args.name if args.name is not None else input("삭제할 카테고리명: ")
        name = service.remove(raw)
        print(f"[삭제 완료] category={name}")

    else:
        raise ValidationError(
            "category 다음에 add / list / remove 중 하나를 입력하세요.",
            hint="python -m budget_app category -help",
        )
    return 0

# 명령 이름 → 처리 함수 연결표
COMMANDS: dict[str, Callable[[argparse.Namespace], int]] = {
    "add": cmd_add,
    "list": cmd_list,
    "search": cmd_search,
    "summary": cmd_summary,
    "budget": cmd_budget,
    "category": cmd_category,
    "update": cmd_update,
    "delete": cmd_delete,
    "import": cmd_import,
    "export": cmd_export,
    "backup": cmd_backup,
    "recurring": cmd_recurring,
}


@handle_errors
def main(argv: Sequence[str] | None = None) -> int:
    """프로그램의 시작점. 종료 코드(0 = 정상)를 돌려준다."""
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command is None:
        parser.print_help()
        return 0

    # 1) 저장 폴더 준비: 처음 실행이면 폴더/파일/기본 카테고리를 만들고 안내한다.
    data_dir = Path(args.data_dir)
    for message in prepare_data_dir(data_dir):
        print(f"[안내] {message}")

    # 2) 로그 준비
    setup_logging(data_dir, verbose=args.verbose)

    # 3) 명령에 맞는 처리 함수를 찾아 실행한다.
    command = COMMANDS[args.command]
    return command(args)
