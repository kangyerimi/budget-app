"""CLI 계층 (식당의 홀)

사용자가 입력한 명령어를 해석하고 결과를 화면에 보여준다.
실제 계산과 규칙은 services.py(주방)에 맡긴다.
"""

import argparse
from typing import Sequence

DEFAULT_DATA_DIR = "./data"
DEFAULT_LIMIT = 10
DEFAULT_TOP = 3


def _new_parser(parent, name: str, help_text: str) -> argparse.ArgumentParser:
    """하위 명령을 하나 만들고, 과제 규칙대로 -help 옵션을 붙인다."""
    parser = parent.add_parser(name, help=help_text, description=help_text, add_help=False)
    parser.add_argument("-help", action="help", help="이 명령의 사용 방법을 보여줍니다.")
    return parser


def build_parser() -> argparse.ArgumentParser:
    """모든 명령어와 옵션을 등록한 '메뉴판'을 만든다."""
    parser = argparse.ArgumentParser(
        prog="python -m budget_app",
        description="콘솔 용돈 기입장: 수입과 지출을 기록하고 월별로 정리합니다.",
        add_help=False,
    )
    parser.add_argument("-help", action="help", help="사용 방법을 보여줍니다.")
    parser.add_argument(
        "-data-dir", dest="data_dir", default=DEFAULT_DATA_DIR,
        help=f"데이터 저장 폴더 (기본: {DEFAULT_DATA_DIR})",
    )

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
    p.add_argument("-type", dest="tx_type", choices=["income", "expense"], help="income 또는 expense")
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
    b.add_argument("-amount", required=True, type=int, help="예산 금액 (양수)")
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
    p.add_argument("-type", dest="tx_type", choices=["income", "expense"], help="새 타입")
    p.add_argument("-category", help="새 카테고리")
    p.add_argument("-amount", type=int, help="새 금액")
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

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """프로그램의 시작점. 종료 코드(0 = 정상)를 돌려준다."""
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command is None:
        parser.print_help()
        return 0

    # 1단계에서는 메뉴판이 주문을 잘 알아듣는지만 확인한다.
    print(f"[준비 중] '{args.command}' 기능은 다음 단계에서 만들어요.")
    print(f"  받은 옵션: {vars(args)}")
    return 0