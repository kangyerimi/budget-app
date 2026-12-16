"""공통 관심사 (포장지): 예외 처리, 실행 로그, 시간 측정 데코레이터.

명령 함수 위에 @이름 으로 씌우면, 함수 내용을 고치지 않고도
공통 기능이 앞뒤로 붙는다.
"""

import functools
import logging
import sys
import time
from argparse import Namespace
from typing import Any, Callable, TypeVar

from budget_app.errors import BudgetAppError

R = TypeVar("R")

logger = logging.getLogger("budget_app")


def handle_errors(func: Callable[..., int]) -> Callable[..., int]:
    """🛡 예외 처리 포장지: 오류를 '[오류] 원인 / [힌트] 해결 방법'으로 바꾸고 종료 코드를 돌려준다."""

    @functools.wraps(func)
    def wrapper(*args: Any, **kwargs: Any) -> int:
        try:
            return func(*args, **kwargs)
        except BudgetAppError as error:              # 우리가 예상한 오류
            print(f"[오류] {error.message}", file=sys.stderr)
            if error.hint:
                print(f"[힌트] {error.hint}", file=sys.stderr)
            return error.exit_code
        except (KeyboardInterrupt, EOFError):       # 입력 중 Ctrl+C 로 취소
            print("\n[중단] 입력을 취소했습니다. 저장된 내용은 없습니다.", file=sys.stderr)
            return 130
        except Exception as error:                   # 예상하지 못한 오류 (안전망)
            print(f"[오류] 예상하지 못한 문제가 발생했습니다: {error}", file=sys.stderr)
            print("[힌트] 입력값을 다시 확인하거나, -help 로 사용 방법을 확인하세요.", file=sys.stderr)
            return 1

    return wrapper


def log_command(func: Callable[..., int]) -> Callable[..., int]:
    """📝 실행 로그 포장지: 명령의 시작과 끝(종료 코드)을 로그로 남긴다."""

    @functools.wraps(func)
    def wrapper(args: Namespace, *rest: Any, **kwargs: Any) -> int:
        name = getattr(args, "command", func.__name__)
        logger.info("시작: %s %s", name, vars(args))
        try:
            code = func(args, *rest, **kwargs)
        except BudgetAppError as error:
            logger.warning("실패: %s (%s)", name, error.message)
            raise                                     # 오류는 바깥 포장지(handle_errors)로 넘긴다
        logger.info("종료: %s (종료 코드 %d)", name, code)
        return code

    return wrapper


def timed(func: Callable[..., R]) -> Callable[..., R]:
    """⏱ 시간 측정 포장지: 함수가 실행되는 데 걸린 시간을 로그로 남긴다."""

    @functools.wraps(func)
    def wrapper(*args: Any, **kwargs: Any) -> R:
        start = time.perf_counter()
        try:
            return func(*args, **kwargs)
        finally:                                      # 성공하든 실패하든 시간은 기록한다
            elapsed_ms = (time.perf_counter() - start) * 1000
            logger.info("실행 시간: %s %.2fms", func.__name__, elapsed_ms)

    return wrapper