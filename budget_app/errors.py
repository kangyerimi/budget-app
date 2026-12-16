"""오류 정의 (안내 방송): 사용자에게 보여줄 원인과 해결 힌트를 담는다.

스택트레이스(복잡한 에러 화면) 대신, 이 오류들을 잡아서
"[오류] 원인 / [힌트] 해결 방법" 형태로 보여준다. (4단계)
"""


class BudgetAppError(Exception):
    """이 프로그램의 모든 오류의 부모. 원인(message)과 힌트(hint)를 함께 담는다."""

    exit_code: int = 1      # 프로그램 종료 코드 (0이 아닌 값 = 오류)

    def __init__(self, message: str, hint: str = "") -> None:
        super().__init__(message)
        self.message = message
        self.hint = hint


class ValidationError(BudgetAppError):
    """입력값이 규칙에 맞지 않을 때 (날짜 형식, 음수 금액 등)"""

    exit_code = 2


class NotFoundError(BudgetAppError):
    """찾는 데이터가 없을 때 (없는 id 등)"""

    exit_code = 3


class StorageError(BudgetAppError):
    """파일을 읽거나 쓰다가 문제가 생겼을 때"""

    exit_code = 4