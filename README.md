# 💰 나만의 용돈 기입장 (Python 콘솔 앱)

수입과 지출을 기록하고, 월별로 정리하고, 예산을 관리하는 콘솔 프로그램입니다.
Python 표준 라이브러리만 사용했고, 데이터는 JSONL 파일에 저장합니다.
10만 건 데이터로 성능을 측정해 병목을 찾고, 쓰기 작업을 최대 10배 빠르게 개선했습니다.

![월별 요약 화면](docs/screenshots/37_budget_summary.png)

> 📸 **증빙:** 1월 예산을 정한 뒤 총 수입, 총 지출, 잔액, 예산 사용률, 지출 TOP 3 출력

## 목차

1. [프로젝트 개요](#1-프로젝트-개요)
2. [실행 환경](#2-실행-환경)
3. [실행 방법](#3-실행-방법)
4. [수행 체크리스트](#4-수행-체크리스트)
5. [파일 구조와 설계](#5-파일-구조와-설계)
6. [데이터 저장: 위치 · 형식 · 재실행](#6-데이터-저장-위치--형식--재실행)
7. [저장 형식 선택: JSONL vs CSV](#7-저장-형식-선택-jsonl-vs-csv)
8. [명령어 사용법과 예시](#8-명령어-사용법과-예시)
9. [CSV 가져오기 · 내보내기](#9-csv-가져오기--내보내기)
10. [보너스: backup · recurring · 표 정렬](#10-보너스-backup--recurring--표-정렬)
11. [입력 검증 · 오류 처리 · 종료 코드](#11-입력-검증--오류-처리--종료-코드)
12. [안전한 저장과 복구](#12-안전한-저장과-복구)
13. [사용한 Python 문법](#13-사용한-python-문법)
14. [대량 데이터 성능: 10만 건 측정과 개선](#14-대량-데이터-성능-10만-건-측정과-개선)
15. [테스트](#15-테스트)
16. [개발 과정](#16-개발-과정)
17. [트러블슈팅](#17-트러블슈팅)
18. [평가 피드백 반영 내역](#18-평가-피드백-반영-내역)
19. [배운 점과 향후 개선](#19-배운-점과-향후-개선)

---

## 1. 프로젝트 개요

**미션 목표:** 명령어로 거래를 추가 · 조회 · 검색 · 수정 · 삭제하고, 월별 요약과 예산을 관리하는 콘솔 앱을 만든다. 데이터 모델, 파일 저장, 입력 검증, 오류 처리를 계층별로 나누어 설계한다.

| 영역 | 한 일 |
|---|---|
| 명령어 | `add`, `list`, `search`, `summary`, `budget`, `category`, `update`, `delete`, `import`, `export` (필수 10개) + `backup`, `recurring` (보너스) |
| 옵션 | 대시 하나 형식(`-limit`, `-month`), 모든 명령어에 `-help` |
| 저장 | `./data` 폴더의 JSONL 파일 4개, `-data-dir` 로 폴더 변경 |
| 검증 | 날짜 · 월 · 타입 · 카테고리 · 금액 · 태그 검사, 대화형 입력은 틀리면 다시 묻기 |
| 오류 | `[오류] 원인` / `[힌트] 해결 방법` 형식, 스택 트레이스 없음, 오류 종류별 종료 코드 |
| 문법 | dataclass, 제너레이터, 데코레이터, 타입 힌트, 모듈 8개로 분리 |
| 성능 | 10만 건 측정 → update 10.5배, import 8.0배, summary 4.8배 개선 |
| 테스트 | `unittest` 테스트 25개 |

외부 라이브러리 없이 Python 표준 라이브러리만 사용했습니다.

---

## 2. 실행 환경

| 항목 | 값 |
|---|---|
| OS | Windows |
| Python | 3.15 (3.10 이상이면 실행 가능: `X \| None` 타입 힌트 사용) |
| 에디터 | Visual Studio Code |
| 터미널 | PowerShell |
| 외부 라이브러리 | 없음 (표준 라이브러리만 사용) |

---

## 3. 실행 방법

```powershell
# 1. 저장소 복제
git clone https://github.com/kangyerimi/budget-app.git
cd budget-app

# 2. 도움말 보기
python -m budget_app -help

# 3. 첫 거래 추가 (처음 실행하면 data 폴더와 저장 파일이 자동으로 만들어짐)
python -m budget_app add

# 4. 테스트 실행
python -m unittest discover tests -v

# 5. 10만 건 성능 측정 (선택)
python tools/benchmark.py
```

`budget_app` 폴더 안의 `__main__.py` 덕분에 `python -m budget_app` 으로 실행합니다.

**공통 옵션** (명령어 **앞**에 씁니다)

| 옵션 | 뜻 | 예 |
|---|---|---|
| `-help` | 사용 방법 보기 (모든 명령어에 있음) | `python -m budget_app search -help` |
| `-data-dir` | 데이터 폴더 바꾸기 (기본 `./data`) | `python -m budget_app -data-dir D:\my_data list` |
| `-verbose` | 실행 로그와 실행 시간을 화면에도 표시 | `python -m budget_app -verbose list` |

종료 코드는 PowerShell에서 `echo $LASTEXITCODE` 로 확인할 수 있습니다.

![도움말](docs/screenshots/44_help.png)

> 📸 **증빙:** `-help` 로 공통 옵션과 전체 명령어 출력

---

## 4. 수행 체크리스트

- [x] 명령어 10개: add, list, search, summary, budget, category, update, delete, import, export
- [x] 대시 하나 옵션, 모든 명령어 `-help`
- [x] JSONL 파일 저장(거래 · 카테고리 · 예산 분리), 첫 실행 시 자동 생성, 재실행 시 그대로 복원, `-data-dir`
- [x] 대화형 add + 입력이 틀리면 다시 묻기
- [x] list 최신순 + `-limit`
- [x] search 조건 6가지 (`-from`, `-to`, `-category`, `-type`, `-q`, `-tag`)
- [x] update(바꿀 항목만 옵션으로) · delete, 원자적 파일 교체
- [x] category add / list / remove (거래나 반복 내역이 쓰는 카테고리 · 마지막 카테고리 삭제 차단)
- [x] budget set / show, summary (총수입 · 총지출 · 잔액 · 지출 TOP N · 예산 사용률 · 초과 경고)
- [x] import / export CSV (UTF-8, 제목 줄, 정해진 6개 칸)
- [x] `[오류]` / `[힌트]` 메시지, 스택 트레이스 없음, 종료 코드 (성공 0, 오류 1 · 2 · 3 · 4 · 130)
- [x] dataclass, 제너레이터, 데코레이터, 타입 힌트, 모듈 3개 이상
- [x] JSONL vs CSV 비교와 선택 이유 ([7장](#7-저장-형식-선택-jsonl-vs-csv))
- [x] 10만 건 병목 측정과 개선 수치 ([14장](#14-대량-데이터-성능-10만-건-측정과-개선))
- [x] 표준 라이브러리만 사용
- [x] 보너스: backup, recurring(반복 내역), 표 정렬 출력
- [x] unittest 테스트 25개

---

## 5. 파일 구조와 설계

```
budget-app/
├── budget_app/
│   ├── __init__.py      # 버전 정보
│   ├── __main__.py      # python -m budget_app 으로 실행할 때 시작점
│   ├── cli.py           # 명령어 해석, 대화형 입력, 화면 출력
│   ├── services.py      # 입력 검증, 검색, 요약, 예산, CSV, 반복 내역 규칙
│   ├── storage.py       # JSONL · CSV 파일 읽기 · 쓰기, 백업
│   ├── formatter.py     # 거래를 한 줄 / 표 모양 글자로 만들기
│   ├── models.py        # 데이터 모양 (dataclass)
│   ├── decorators.py    # 오류 처리 · 실행 로그 · 시간 측정 데코레이터
│   └── errors.py        # 오류 종류와 종료 코드
├── tests/
│   └── test_budget_app.py   # unittest 테스트 25개
├── tools/
│   └── benchmark.py     # 10만 건 성능 측정 스크립트
├── samples/
│   └── import.csv       # import 연습용 CSV (일부러 잘못된 줄 2개 포함)
├── docs/screenshots/    # README에 넣은 실행 화면
├── data/                # 실행하면 자동으로 생김 (.gitignore 로 업로드 제외)
└── README.md
```

### 5.1 계층을 나눈 기준

요청은 **CLI → 서비스 → 저장소** 한 방향으로만 흐르고, 각 계층은 자기 일만 합니다.

| 계층 | 파일 | 맡은 일 | **하지 않는 일** |
|---|---|---|---|
| CLI | `cli.py` | 명령어 · 옵션 해석, 질문하고 입력 받기, 결과 `print` | 규칙 판단(금액이 맞는지 등), 파일 열기 |
| 출력 모양 | `formatter.py` | 거래를 한 줄 · 표 글자로 바꾸기, 한글 폭 맞추기 | `print`, 계산, 파일 접근 |
| 서비스 | `services.py` | 검증 규칙, 검색 · 요약 계산, 예산 · CSV · 반복 내역 규칙 | `print`, 파일 형식(JSON) 다루기 |
| 저장소 | `storage.py` | JSONL · CSV 읽기 · 쓰기, 원자적 교체, 백업 | 값이 올바른지 판단, 화면 출력 |
| 모델 | `models.py` | 데이터 모양과 dict 변환 | 검증, 저장, 출력 |
| 공통 | `decorators.py`, `errors.py` | 오류 → 메시지 · 종료 코드, 로그, 시간 측정 | 기능 로직 |

예를 들어 `add` 는 이렇게 흐릅니다.

```
cli.cmd_add          → 날짜·타입·금액을 묻고, parse_date 등으로 검사 (틀리면 다시 묻기)
  └ services.TransactionService.add  → 새 id 붙여 Transaction 만들기
      └ storage.TransactionRepository.add → JSONL 파일 끝에 한 줄 덧붙이기
cli.cmd_add          → "[저장 완료] id=TX-000003" 출력
```

이렇게 나눈 덕분에 14장의 성능 개선은 **`storage.py` 와 `services.py` 일부만** 고치고, 화면(`cli.py`)은 한 줄도 바꾸지 않았습니다.

### 5.2 데이터 클래스 (`models.py`)

| 클래스 | 역할 한 줄 요약 |
|---|---|
| `Transaction` | 거래 한 건 (id, 타입, 날짜, 금액, 카테고리, 메모, 태그). `month` 로 'YYYY-MM' 을 꺼냄 |
| `Budget` | 한 달 예산 (달, 금액) |
| `Category` | 카테고리 이름 하나 |
| `MonthlySummary` | summary 결과 묶음. 잔액 · 예산 사용률 · 초과 여부를 `@property` 로 계산 |
| `RecurringRule` | 매달 반복되는 거래 규칙 (며칠, 금액, 카테고리, 이미 만든 달 목록) |

모든 클래스는 `to_dict()` / `from_dict()` 로 JSONL 한 줄과 서로 바뀝니다.

---

## 6. 데이터 저장: 위치 · 형식 · 재실행

### 6.1 저장 위치

기본 위치는 실행한 폴더 아래의 `./data` 이고, `-data-dir` 로 바꿀 수 있습니다.

| 파일 | 내용 | 한 줄 예시 |
|---|---|---|
| `transactions.jsonl` | 거래 | `{"id": "TX-000003", "type": "expense", "date": "2024-02-03", "amount": 30000, "category": "food", "memo": "친구랑 저녁", "tags": ["meal", "friend"]}` |
| `categories.jsonl` | 카테고리 | `{"name": "food"}` |
| `budgets.jsonl` | 월 예산 | `{"month": "2024-02", "amount": 40000}` |
| `recurring.jsonl` | 반복 내역 (보너스) | `{"id": "RC-001", "type": "expense", "day": 31, "amount": 150000, "category": "rent", "memo": "월세", "applied": ["2024-02"]}` |
| `app.log` | 실행 로그 | `2026-12-31 21:15:45 [INFO] 종료: list (종료 코드 0)` |
| `backups/` | 백업 zip (보너스) | `backup-20261231-211540.zip` |

거래 · 카테고리 · 예산을 **파일 하나에 섞지 않고 나눈 이유:** 성격이 다르기 때문입니다. 거래는 계속 늘어나고 자주 덧붙이지만, 카테고리와 예산은 몇 줄뿐이고 가끔 바뀝니다. 나누어 두면 예산을 바꿀 때 거래 10만 줄을 다시 쓰지 않아도 됩니다.

### 6.2 거래 필드

| 필드 | 타입 | 규칙 |
|---|---|---|
| `id` | 문자열 | `TX-` + 6자리 번호, 자동 생성 (가장 큰 번호 + 1) |
| `type` | 문자열 | `income`(수입) 또는 `expense`(지출) |
| `date` | 문자열 | `YYYY-MM-DD`, 실제로 있는 날짜 |
| `amount` | 정수 | 1 이상의 원 단위 정수 |
| `category` | 문자열 | 등록된 카테고리 |
| `memo` | 문자열 | 선택 |
| `tags` | 문자열 목록 | 선택, 소문자, 중복 제거 |

![저장된 파일 내용](docs/screenshots/31_add_jsonl.png)

> 📸 **증빙:** 거래가 `transactions.jsonl` 에 한 줄에 한 건씩 저장됨

### 6.3 처음 실행 → 다시 실행 (복원 흐름)

**처음 실행할 때:** 폴더와 파일 4개, 기본 카테고리 5개를 만들고 `[안내]` 로 알려줍니다.

```
> python -m budget_app category list
[안내] 데이터 폴더를 만들었습니다: data
[안내] 저장 파일을 만들었습니다: data\transactions.jsonl
[안내] 저장 파일을 만들었습니다: data\categories.jsonl
[안내] 저장 파일을 만들었습니다: data\budgets.jsonl
[안내] 저장 파일을 만들었습니다: data\recurring.jsonl
[안내] 기본 카테고리를 만들었습니다: food, transport, rent, salary, etc
- food (사용 0건)
...
```

**두 번째부터:** 이미 있는 파일은 그대로 두므로 `[안내]` 가 나오지 않습니다.

```
> python -m budget_app category list
- food (사용 0건)
- transport (사용 0건)
...
```

**거래를 넣고 프로그램을 끝낸 뒤 다시 실행하면:** 프로그램은 메모리에 아무것도 들고 있지 않고, 명령을 실행할 때마다 파일에서 읽기 때문에 지난번에 넣은 거래가 그대로 나옵니다.

```
> python -m budget_app add          (4건 추가 후 터미널 종료)
...
> python -m budget_app list         (새 터미널에서 다시 실행)
ID        | 날짜       | 타입    | 카테고리  |        금액 | 메모        | 태그
----------+------------+---------+-----------+-------------+-------------+--------------
TX-000004 | 2024-02-14 | expense | transport |    12,500원 | 버스 충전   |
TX-000003 | 2024-02-03 | expense | food      |    30,000원 | 친구랑 저녁 | #meal #friend
TX-000001 | 2024-01-25 | income  | salary    | 3,000,000원 | 월급        |
TX-000002 | 2024-01-05 | expense | rent      |   150,000원 | 월세        |
```

카테고리 파일이 비어 있으면(전부 지워졌으면) 다음 실행 때 기본 카테고리를 다시 만듭니다.

---

## 7. 저장 형식 선택: JSONL vs CSV

거래를 저장하는 형식으로 **JSONL**(한 줄에 JSON 하나)과 **CSV**(쉼표로 나눈 표)를 비교했습니다.

### 7.1 같은 거래를 두 형식으로 쓰면

```
JSONL: {"id": "TX-000003", "type": "expense", "date": "2024-02-03", "amount": 30000, "category": "food", "memo": "친구랑, 저녁", "tags": ["meal", "friend"]}
CSV:   TX-000003,2024-02-03,expense,food,30000,"친구랑, 저녁","meal,friend"
```

### 7.2 비교

| 기준 | JSONL | CSV | 이 앱에서 중요한가 |
|---|---|---|---|
| 한 줄 = 한 건 | ⭕ | ⭕ | 둘 다 끝에 한 줄만 덧붙이면 추가 가능 |
| 값의 종류(타입) | ⭕ 숫자는 숫자, 목록은 목록으로 저장 (`30000`, `["meal","friend"]`) | ❌ 모두 글자. 읽을 때마다 `int()` 변환, 태그는 쉼표로 다시 나눠야 함 | **중요**: 금액 계산, 태그 목록 |
| 칸이 늘어날 때 | ⭕ 이름표(`"applied":`)가 붙어 있어 새 칸을 넣어도 옛 줄을 그대로 읽음 | ❌ 칸 순서가 전부이므로 칸을 추가하면 제목 줄과 모든 줄을 고쳐야 함 | **중요**: 기능을 추가하면 칸도 늘어남. `memo`, `tags`, `applied` 는 줄에 없으면 기본값으로 읽도록 만들어 둠 |
| 쉼표 · 따옴표 · 줄바꿈이 든 메모 | ⭕ JSON 규칙대로 자동 처리 | △ 따옴표로 감싸는 규칙이 복잡하고, 엑셀 등 프로그램마다 다르게 해석 | 메모에 `친구랑, 저녁` 같은 글이 자주 들어감 |
| 코드와의 연결 | ⭕ `asdict()` → `json.dumps` 로 dataclass 와 바로 바뀜 | △ 칸 순서를 코드에 따로 맞춰야 함 | 모델 계층을 단순하게 유지 |
| 파일 크기 (10만 건 실측) | 13.2 MB | **5.5 MB** | CSV가 작음 (이름표를 매 줄 반복하지 않기 때문) |
| 전체 읽기 속도 (10만 건 실측) | 383 ms | **321 ms** (형 변환 포함) | CSV가 약간 빠름 |
| 사람이 열어 보기 | △ 메모장으로 읽을 수 있음 | ⭕ 엑셀에서 바로 표로 열림 | 사람과 주고받을 때는 CSV가 편함 |

### 7.3 선택 이유

- **저장 형식은 JSONL** 로 했습니다. CSV가 파일 크기(약 2.4배 작음)와 읽기 속도(약 16% 빠름)에서 앞서지만, 이 앱은 **금액을 계산하고 태그 목록을 다루고, 기능을 추가하면서 칸이 늘어나기** 때문입니다. 예를 들어 반복 내역의 `applied`(이미 만든 달 목록)는 CSV 한 칸에 넣기 어려운 목록이지만, JSONL에서는 그대로 저장됩니다. 나중에 칸이 늘어나도 `from_dict` 에서 기본값만 정해 두면 옛 줄을 고치지 않고 읽을 수 있습니다. 10만 건에서도 크기 13 MB, 읽기 0.4초 정도라 용돈 기입장 규모에서는 차이가 문제되지 않습니다.
- **주고받는 형식은 CSV** 로 했습니다. `import` / `export` 는 사람이 엑셀로 열어 보거나 다른 프로그램의 데이터를 가져오는 용도라서, 누구나 여는 CSV가 맞습니다.
- 즉, **프로그램이 쓰는 파일은 JSONL, 사람과 주고받는 파일은 CSV** 로 역할을 나눴습니다.

---

## 8. 명령어 사용법과 예시

> 아래 예시는 실제 실행 결과입니다. 명령어 앞의 `python -m budget_app` 은 줄여서 `>` 로 표시했습니다.

### 8.1 add: 거래 추가 (대화형)

```
> add
날짜 (YYYY-MM-DD, 엔터 = 2026-12-31): 2024-02-03
타입 (income/expense): expense
등록된 카테고리: food, transport, rent, salary, etc
카테고리: food
금액 (원): 30000
메모 (없으면 엔터): 친구랑 저녁
태그 (쉼표로 구분, 없으면 엔터): meal, friend, meal
[저장 완료] id=TX-000003
```

- 날짜에서 엔터만 누르면 오늘 날짜가 들어갑니다.
- 저장은 질문이 모두 끝난 뒤 한 번만 합니다.
- 태그 `meal, friend, meal` 은 중복이 빠져 `["meal", "friend"]` 로 저장됩니다.

![거래 추가](docs/screenshots/28_add_save.png)

> 📸 **증빙:** 거래를 저장하고 새 id 출력

**입력이 틀리면 그 항목만 다시 묻습니다.**

```
날짜 (YYYY-MM-DD, 엔터 = 2026-12-31): 2024-13-01
[오류] '2024-13-01'은(는) 올바른 날짜가 아닙니다.
[힌트] YYYY-MM-DD 형식으로, 실제로 있는 날짜를 입력하세요. 예: 2024-01-25
날짜 (YYYY-MM-DD, 엔터 = 2026-12-31): 2024-01-05
타입 (income/expense): spend
[오류] 'spend'은(는) 거래 타입으로 쓸 수 없습니다.
[힌트] income(수입) 또는 expense(지출) 중 하나를 입력하세요.
타입 (income/expense): expense
...
금액 (원): -5
[오류] 금액은 1원 이상이어야 합니다.
[힌트] 빼기 기호 없이 입력하세요. 예: 15000
```

![다시 입력받기](docs/screenshots/29_add_retry.png)

> 📸 **증빙:** 없는 날짜, 잘못된 타입, 등록 안 된 카테고리, 음수 금액을 막고 다시 입력받음

**입력 중 `Ctrl+C`** 를 누르면 아무것도 저장하지 않고 종료 코드 130으로 끝납니다.

```
[중단] 입력을 취소했습니다. 저장된 내용은 없습니다.
```

![입력 취소](docs/screenshots/30_add_cancel.png)

> 📸 **증빙:** 입력을 취소하면 저장하지 않고 종료 코드 130

### 8.2 list: 최신순 목록

| 옵션 | 뜻 | 기본값 |
|---|---|---|
| `-limit` | 보여줄 개수 (1 이상) | 10 |

```
> list -limit 2
ID        | 날짜       | 타입    | 카테고리  |     금액 | 메모        | 태그
----------+------------+---------+-----------+----------+-------------+--------------
TX-000004 | 2024-02-14 | expense | transport | 12,500원 | 버스 충전   |
TX-000003 | 2024-02-03 | expense | food      | 30,000원 | 친구랑 저녁 | #meal #friend

> list -limit 0
[오류] 보여줄 개수는 1 이상이어야 합니다.
[힌트] 예: list -limit 5
```

날짜가 늦은 순서로, 날짜가 같으면 나중에 등록한 거래가 먼저 나옵니다. 저장된 거래가 없으면 `[안내] 저장된 거래가 없습니다. add 로 거래를 추가하세요.` 를 보여줍니다.

![거래 목록과 백업](docs/screenshots/41_table_backup.png)

> 📸 **증빙:** 최신순 거래 목록을 표로 출력 (아래쪽은 [10.1](#101-backup-저장-파일-백업)의 백업 결과)

### 8.3 search: 조건 검색

| 옵션 | 뜻 | 예 |
|---|---|---|
| `-from` / `-to` | 기간 (해당 날짜 포함) | `-from 2024-01-01 -to 2024-01-31` |
| `-category` | 카테고리 | `-category food` |
| `-type` | `income` / `expense` | `-type expense` |
| `-q` | 메모에 들어간 단어 (대소문자 무시) | `-q 친구` |
| `-tag` | 태그 | `-tag friend` |

조건을 여러 개 주면 **모두** 만족하는 거래만 보여줍니다.

```
> search -from 2024-01-01 -to 2024-01-31
ID        | 날짜       | 타입    | 카테고리 |        금액 | 메모 | 태그
----------+------------+---------+----------+-------------+------+-----
TX-000001 | 2024-01-25 | income  | salary   | 3,000,000원 | 월급 |
TX-000002 | 2024-01-05 | expense | rent     |   150,000원 | 월세 |
[검색 완료] 2건

> search -category food -type expense
ID        | 날짜       | 타입    | 카테고리 |     금액 | 메모        | 태그
----------+------------+---------+----------+----------+-------------+--------------
TX-000003 | 2024-02-03 | expense | food     | 30,000원 | 친구랑 저녁 | #meal #friend
[검색 완료] 1건

> search -tag friend
ID        | 날짜       | 타입    | 카테고리 |     금액 | 메모        | 태그
----------+------------+---------+----------+----------+-------------+--------------
TX-000003 | 2024-02-03 | expense | food     | 30,000원 | 친구랑 저녁 | #meal #friend
[검색 완료] 1건

> search -q 영화
[안내] 조건에 맞는 거래가 없습니다.

> search -from 2024-02-01 -to 2024-01-01
[오류] 시작 날짜(2024-02-01)가 끝 날짜(2024-01-01)보다 늦습니다.
[힌트] -from 에는 앞 날짜, -to 에는 뒤 날짜를 입력하세요.

> search -category snack
[오류] 'snack' 카테고리는 없습니다.
[힌트] 등록된 카테고리: food, transport, rent, salary, etc
```

![검색 결과 없음과 날짜 오류](docs/screenshots/36_search_error.png)

> 📸 **증빙:** 맞는 거래가 없을 때의 안내, 날짜 순서가 틀렸을 때의 오류

### 8.4 update: 수정 (바꿀 항목만 옵션으로)

옵션: `-id`(필수), `-date`, `-type`, `-category`, `-amount`, `-memo`, `-tags`. **지정하지 않은 항목은 그대로** 둡니다. id는 소문자로 써도 됩니다.

```
> update -id TX-000003 -amount 35000 -tags "meal,friend,birthday"
[수정 완료] TX-000003 | 2024-02-03 | expense | food | 35,000원 | 친구랑 저녁 | #meal #friend #birthday

> update -id tx-000004 -category food -memo "버스 대신 택시"
[수정 완료] TX-000004 | 2024-02-14 | expense | food | 12,500원 | 버스 대신 택시

> update -id TX-000004 -amount 0
[오류] 금액은 1원 이상이어야 합니다.
[힌트] 빼기 기호 없이 입력하세요. 예: 15000

> update -id TX-000003
[오류] 바꿀 항목이 없습니다.
[힌트] 예: update -id TX-000001 -memo 점심

> update -id TX-999 -memo x
[오류] 'TX-999' 거래는 없는 데이터입니다.
[힌트] list 로 거래 id를 확인하세요. 예: TX-000001
```

![거래 수정](docs/screenshots/33_update.png)

> 📸 **증빙:** 메모만 수정, 없는 id는 오류로 안내

### 8.5 delete: 삭제

```
> delete -id TX-000002
[삭제 완료] TX-000002 | 2024-01-05 | expense | rent | 150,000원 | 월세

> delete -id TX-000002
[오류] 'TX-000002' 거래는 없는 데이터입니다.
[힌트] list 로 거래 id를 확인하세요. 예: TX-000001
```

![거래 삭제](docs/screenshots/34_delete.png)

> 📸 **증빙:** 삭제 성공, 이미 지운 id를 다시 지우면 오류로 안내

### 8.6 category: 카테고리 관리

**삭제 제한 규칙 (먼저 확인하세요)**
1. **사용 중인 카테고리는 삭제할 수 없습니다.** 그 카테고리를 쓰는 거래가 하나라도 있으면 막고, 몇 건인지 알려줍니다. 거래가 카테고리 없이 남는 것을 막기 위해서입니다. 반복 내역(`recurring`)이 쓰는 카테고리도 같은 이유로 막습니다.
2. **마지막 남은 카테고리는 삭제할 수 없습니다.** 카테고리가 하나도 없으면 `add` 를 할 수 없기 때문입니다.
3. 이름은 앞뒤 공백을 지우고 **소문자로 통일**합니다. 글자 · 숫자 · `_` · `-` 로 1~20자 (한글 가능, 띄어쓰기 · 쉼표 불가).

```
> category list
- food (사용 2건)
- transport (사용 0건)
- rent (사용 1건)
- salary (사용 1건)
- etc (사용 0건)

> category add -name cafe
[저장 완료] category=cafe

> category add -name cafe
[오류] 'cafe' 카테고리는 이미 있습니다.
[힌트] category list 로 목록을 확인하세요.

> category add -name "my cafe"
[오류] 'my cafe'은(는) 카테고리 이름으로 쓸 수 없습니다.
[힌트] 글자, 숫자, _, - 만 써서 1~20자로 입력하세요. (띄어쓰기, 쉼표 불가)

> category remove -name food
[오류] 'food' 카테고리를 사용하는 거래가 2건 있어서 삭제할 수 없습니다.
[힌트] update -id <id> -category <다른 카테고리> 로 바꾼 뒤 다시 삭제하세요.

> category remove -name rent                    (거래는 없지만 반복 내역 RC-001이 쓰는 경우)
[오류] 'rent' 카테고리를 사용하는 반복 내역이 있어서 삭제할 수 없습니다: RC-001
[힌트] recurring remove -id RC-001 로 반복 내역을 먼저 삭제하세요.

> category remove -name snack
[오류] 'snack' 카테고리는 없습니다.
[힌트] category list 로 목록을 확인하세요.

> category remove -name cafe
[삭제 완료] category=cafe
```

`-name` 없이 `category add` 를 실행하면 대화형으로 묻고, 틀리면 다시 묻습니다.

![카테고리 관리](docs/screenshots/45_category.png)

> 📸 **증빙:** 추가와 목록, 안 쓰는 카테고리 삭제, 사용 중인 카테고리는 삭제 막기

### 8.7 budget: 월 예산 (set / show)

```
> budget set -month 2024-02 -amount 40000
[저장 완료] 2024-02 예산 40,000원

> budget show -month 2024-02
2024-02 예산: 40,000원

> budget set -month 2024-02 -amount 50000        (같은 달에 다시 set → 새 금액으로 바뀜)
[저장 완료] 2024-02 예산 50,000원

> budget show -month 2024-05
[오류] 2024-05 예산이 없습니다.
[힌트] 예: budget set -month 2024-05 -amount 500000
```

### 8.8 summary: 월별 요약

| 옵션 | 뜻 | 기본값 |
|---|---|---|
| `-month` | 정리할 달 (필수) | — |
| `-top` | 지출 TOP 개수 (1 이상) | 3 |

**예 1) 1월: 예산 120,000원, 지출 150,000원 → 초과 경고**

```
> summary -month 2024-01
[2024-01 요약]
총 수입: 3,000,000원
총 지출: 150,000원
잔액: 2,850,000원
예산: 120,000원 (사용률 125.0%)
[경고] 예산을 30,000원 넘었습니다.

지출 TOP 3
1) rent 150,000원
```

**예 2) 2월: 예산 40,000원, 지출 42,500원 → 초과 경고, TOP 2개**

```
> summary -month 2024-02
[2024-02 요약]
총 수입: 0원
총 지출: 42,500원
잔액: -42,500원
예산: 40,000원 (사용률 106.2%)
[경고] 예산을 2,500원 넘었습니다.

지출 TOP 3
1) food 30,000원
2) transport 12,500원
```

**예 3) 예산을 50,000원으로 올린 뒤 → 경고 없음, `-top 1`**

```
> summary -month 2024-02 -top 1
[2024-02 요약]
총 수입: 0원
총 지출: 42,500원
잔액: -42,500원
예산: 50,000원 (사용률 85.0%)

지출 TOP 1
1) food 42,500원
```

**예 4) 거래가 없는 달 / 잘못된 옵션**

```
> summary -month 2024-05
[안내] 2024-05 데이터 없음

> summary -month 2024-02 -top 0
[오류] TOP 개수는 1 이상이어야 합니다.
[힌트] 예: summary -month 2024-01 -top 3
```

![예산 초과와 데이터 없음](docs/screenshots/38_summary_over_budget.png)

> 📸 **증빙:** 예산을 넘은 2월은 경고, 거래가 없는 5월은 "데이터 없음"

---

## 9. CSV 가져오기 · 내보내기

### 9.1 CSV 형식 (인코딩 · 제목 줄 · 칸)

CSV 파일은 **UTF-8** 로 저장하고, **첫 줄은 제목 줄** `date,type,category,amount,memo,tags` 이며, 그 아래 한 줄이 거래 한 건입니다. 칸 이름과 순서는 `storage.py` 의 `CSV_COLUMNS` 상수 하나로 정해 두고, 가져오기 · 내보내기가 모두 이 상수를 씁니다. 가져올 때는 엑셀이 파일 맨 앞에 붙이는 표시(BOM)가 있어도 읽을 수 있게 `utf-8-sig` 로 열고, 제목 줄에 `date`, `type`, `category`, `amount` 가 없으면 무엇이 빠졌는지 알려주고 멈춥니다. `memo`, `tags` 칸은 비어 있어도 됩니다.

| 칸 | 필수 | 규칙 | 예 |
|---|---|---|---|
| `date` | ⭕ | `YYYY-MM-DD`, 실제 있는 날짜 | `2024-03-01` |
| `type` | ⭕ | `income` / `expense` | `expense` |
| `category` | ⭕ | 등록된 카테고리 | `food` |
| `amount` | ⭕ | 1 이상의 정수 | `12000` |
| `memo` | | 자유 | `점심` |
| `tags` | | 쉼표로 구분. 여러 개면 칸 전체를 큰따옴표로 감쌈 | `"meal,friend"` |

```csv
date,type,category,amount,memo,tags
2024-03-01,income,salary,3000000,월급,
2024-03-02,expense,food,12000,점심,"meal,friend"
```

### 9.2 import: 가져오기 (부분 성공 + 원자적 저장)

```
> import -from samples\import.csv
[건너뜀] 7번째 줄: '2024-03-40'은(는) 올바른 날짜가 아닙니다.
[건너뜀] 8번째 줄: 'snack' 카테고리는 없습니다.
[완료] imported=5, skipped=2
```

**가져오기 정책**

| 상황 | 처리 | 이유 |
|---|---|---|
| 줄 하나의 값이 규칙에 어긋남 (날짜 · 타입 · 카테고리 · 금액) | 그 줄만 **건너뛰고**, 몇 번째 줄인지와 이유를 보여줌. 나머지는 등록 (**부분 성공**) | 큰 파일에서 한두 줄 때문에 전부 다시 하지 않도록 |
| 제목 줄이 틀림, 파일이 없음, UTF-8 이 아님 | **아무것도 저장하지 않고** 오류로 멈춤 (종료 코드 2 또는 4) | 파일 자체가 잘못된 경우라 일부만 넣는 의미가 없음 |
| 저장하는 도중 문제 발생 (디스크 가득 참 등) | **하나도 저장되지 않음.** 원래 거래 파일 그대로 (**롤백**) | 반쯤 들어간 상태를 막기 위해 |

마지막 줄의 롤백은 **원자적 저장** 덕분입니다. 올바른 줄을 한 줄씩 바로 파일에 덧붙이지 않고, `기존 거래 + 새 거래` 를 임시 파일에 다 쓴 다음 `os.replace` 로 한 번에 바꿉니다. 그래서 "5건 중 3건만 들어간" 상태는 생기지 않습니다. ([12장](#12-안전한-저장과-복구))

```
> import -from nofile.csv
[오류] nofile.csv 파일을 열 수 없습니다. (No such file or directory)
[힌트] 파일 이름과 위치가 맞는지 확인하세요.

> import -from wrong_header.csv
[오류] wrong_header.csv 첫 줄에 필요한 제목이 없습니다: date, type, category, amount
[힌트] 첫 줄을 이렇게 쓰세요: date,type,category,amount,memo,tags
```

같은 CSV를 두 번 가져오면 거래도 두 번 등록됩니다. 같은 날 같은 금액을 두 번 쓰는 일도 실제로 있어서, 프로그램이 마음대로 중복이라고 판단하지 않게 했습니다. 잘못 가져왔을 때를 대비해 먼저 `backup` 을 해 두는 것이 안전합니다.

![CSV 가져오기](docs/screenshots/40_import.png)

> 📸 **증빙:** 올바른 5건은 등록하고, 잘못된 2줄은 이유를 알리고 건너뜀 (`-data-dir` 로 연습용 폴더 사용)

### 9.3 export: 내보내기

```
> export -out march.csv -month 2024-03
[완료] march.csv (5 records)

> export -out out.csv
[오류] 내보낼 달이나 기간을 정해야 합니다.
[힌트] 예: export -out export.csv -month 2024-01

> export -out march.txt -month 2024-03
[오류] 'march.txt'은(는) CSV 파일 이름이 아닙니다.
[힌트] 파일 이름을 .csv 로 끝내세요. 예: export.csv
```

- `-month` 또는 `-from` / `-to` 중 하나가 **꼭 필요**합니다. 실수로 전체 데이터를 내보내지 않게 하기 위해서입니다.
- `export` 로 만든 CSV를 다시 `import` 하면 같은 내용이 들어가는 것을 테스트로 확인했습니다.
- CSV도 임시 파일에 다 쓴 뒤 한 번에 바꿉니다. 도중에 실패하면 원래 있던 CSV가 그대로 남습니다.

![CSV 내보내기](docs/screenshots/39_export.png)

> 📸 **증빙:** 1월 거래 4건을 CSV로 저장, 기간이 없으면 오류로 안내

---

## 10. 보너스: backup · recurring · 표 정렬

### 10.1 backup: 저장 파일 백업

```
> backup
[백업 완료] data\backups\backup-20261231-211540.zip
```

저장 파일 4개를 시각이 들어간 zip 파일 하나로 묶어 `data\backups` 에 만듭니다. 같은 이름이 이미 있으면 덮어쓰지 않습니다. 되돌리는 방법은 [12.3](#123-백업으로-되돌리기-복구-절차)에 있습니다.

### 10.2 recurring: 매달 반복되는 거래

월세 · 월급처럼 매달 같은 거래를 규칙으로 등록해 두고, 한 달치를 한 번에 만듭니다.

```
> recurring add
타입 (income/expense): expense
매달 며칠 (1~31): 31
등록된 카테고리: food, transport, rent, salary, etc
카테고리: rent
금액 (원): 150000
메모 (없으면 엔터): 월세
[저장 완료] id=RC-001

> recurring list
RC-001 | 매달 31일 | expense | rent | 150,000원 | 월세
RC-002 | 매달 25일 | income | salary | 3,000,000원 | 월급

> recurring apply -month 2024-04
[완료] 2024-04 created=2, skipped=0

> recurring apply -month 2024-04
[건너뜀] RC-001: 2024-04 거래를 이미 만들었습니다.
[건너뜀] RC-002: 2024-04 거래를 이미 만들었습니다.
[완료] 2024-04 created=0, skipped=2
```

| 규칙 | 설명 |
|---|---|
| 중복 방지 | 규칙마다 거래를 만든 달을 `applied` 에 기록해서, 같은 달에 두 번 만들지 않음 |
| 월말 보정 | 31일 규칙인데 그 달에 31일이 없으면 마지막 날로 만듦 (4월 → 30일, 2024년 2월 → 29일). `calendar.monthrange` 사용 |
| 삭제 | `recurring remove -id RC-001`. 이미 만든 거래는 그대로 둠 |

![반복 내역](docs/screenshots/42_recurring.png)

> 📸 **증빙:** 이미 만든 4월은 건너뛰고, 31일로 등록한 월세가 4월 30일로 저장됨

### 10.3 표 정렬 출력

`list` 와 `search` 는 결과를 칸이 맞는 표로 보여줍니다. 한글은 화면에서 2칸을 차지해서 글자 수로 맞추면 칸이 어긋나기 때문에, `unicodedata.east_asian_width` 로 **화면 칸 수**를 세서 맞췄습니다. 금액은 오른쪽 정렬했습니다. 이 일은 `formatter.py` 에 따로 두었습니다.

---

## 11. 입력 검증 · 오류 처리 · 종료 코드

### 11.1 검증 규칙

| 항목 | 검사 함수 | 규칙 | 예 (허용) | 예 (거부) |
|---|---|---|---|---|
| 날짜 | `parse_date` | 실제 있는 날짜, `YYYY-MM-DD` | `2024-02-29` | `2024-13-01`, `2024-02-30` |
| 월 | `parse_month` | `YYYY-MM` | `2024-01` | `2024-13` |
| 타입 | `parse_type` | income / expense (대소문자 무시) | `Expense` | `spend` |
| 카테고리 | `parse_category` | 등록된 이름 (대소문자 무시) | `FOOD` | `snack` (등록 안 됨) |
| 금액 | `parse_amount` | 1 이상의 정수 | `15000` | `0`, `-5`, `abc` |
| 반복 날짜 | `parse_day` | 1 ~ 31 | `25` | `32` |
| 태그 | `parse_tags` | 쉼표로 구분, 소문자, 빈 태그 · 중복 제거 | `meal, Meal,` → `["meal"]` | |
| 기간 | `SearchFilter` | 시작 날짜 ≤ 끝 날짜 | | `-from 2024-02-01 -to 2024-01-01` |

검사 함수는 모두 `services.py` 에 있고, 대화형 입력(`add`)과 옵션(`update`, `search`), CSV(`import`)가 **같은 함수**를 씁니다. 그래서 입력 방법이 달라도 규칙은 하나입니다.

### 11.2 오류 메시지 형식

오류는 모두 **`[오류] 원인`** / **`[힌트] 해결 방법`** 두 줄로 보여주고, 스택 트레이스(긴 오류 기록)는 보여주지 않습니다. 오류 내용은 화면 오류 출력(stderr)으로 보냅니다.

**입력 오류의 예** (사용자가 값을 잘못 넣은 경우 → 종료 코드 2)

```
> search -type spend
[오류] 'spend'은(는) 거래 타입으로 쓸 수 없습니다.
[힌트] income(수입) 또는 expense(지출) 중 하나를 입력하세요.

> summary
[오류] 명령어 입력이 올바르지 않습니다: the following arguments are required: -month
[힌트] 'python -m budget_app summary -help' 로 사용 방법을 확인하세요.

> hello
[오류] 명령어 입력이 올바르지 않습니다: argument <command>: invalid choice: 'hello' (choose from 'add', 'list', ...)
[힌트] 'python -m budget_app -help' 로 사용 방법을 확인하세요.
```

**파일 오류의 예** (저장 파일이나 CSV 파일에 문제가 있는 경우 → 종료 코드 4)

```
> list                    (transactions.jsonl 10번째 줄을 일부러 망가뜨린 뒤)
[오류] transactions.jsonl 10번째 줄을 읽을 수 없습니다.
[힌트] 파일을 직접 고쳤다면 그 줄의 JSON 형식과 빠진 항목을 확인하세요.

> -data-dir .gitignore list      (폴더 자리에 파일 이름을 준 경우)
[오류] 데이터 폴더를 준비할 수 없습니다: .gitignore (운영체제가 알려 준 이유)
[힌트] -data-dir 로 쓰기 권한이 있는 다른 폴더를 지정해 보세요.
```

**망가진 줄은 절대 조용히 넘어가지 않습니다.** `list` 와 `summary` 는 JSON 형식이 깨진 줄, 필요한 항목이 빠진 줄을 만나면 몇 번째 줄인지 알리고 멈춥니다. 그 줄을 빼고 계산하면 틀린 합계를 맞는 것처럼 보여 주게 되기 때문입니다.

| 저장 파일의 문제 | 처리 |
|---|---|
| JSON 형식이 깨짐, 필요한 항목이 빠짐 | 몇 번째 줄인지 알리고 종료 코드 4 |
| UTF-8이 아닌 형식으로 저장됨 | UTF-8로 다시 저장하라고 안내하고 종료 코드 4 |
| 메모장이 맨 앞에 표시(BOM)를 붙임 | 문제없이 읽음 |

### 11.3 종료 코드와 실제로 나오는 경우

| 종료 코드 | 오류 종류 (`errors.py`) | 실제로 나오는 경우 (명령 예) |
|---|---|---|
| **0** | 성공 | 모든 명령이 정상으로 끝났을 때 |
| **1** | 예상하지 못한 오류 (안전망) | 코드에 실수가 있어 예상 못 한 예외가 났을 때 (`handle_errors` 의 마지막 `except`) |
| **2** | 입력 · 옵션 오류 (`ValidationError`, argparse) | `list -limit 0`, `list -limit abc`, `search -type spend`, `update -id TX-000001` (바꿀 항목 없음), `category remove -name food` (거래나 반복 내역이 사용 중), `export -out a.csv` (기간 없음), `summary` (`-month` 빠짐), 없는 명령어 |
| **3** | 찾는 데이터 없음 (`NotFoundError`) | `update -id TX-999 -memo x`, `delete -id TX-000099`, `budget show -month 2024-05` (예산 없음), `category remove -name snack`, `recurring apply` (규칙 없음), `recurring remove -id RC-009` |
| **4** | 파일 읽기 · 쓰기 오류 (`StorageError`) | 망가진 JSONL 줄, `import -from nofile.csv`, `-data-dir` 에 쓸 수 없는 위치, 백업 파일을 만들 수 없음 |
| **130** | 사용자가 입력을 취소함 | `add`, `recurring add`, `category add` 대화형 입력 중 `Ctrl+C` |

```
> update -id TX-999 -memo x
[오류] 'TX-999' 거래는 없는 데이터입니다.
[힌트] list 로 거래 id를 확인하세요. 예: TX-000001
> echo $LASTEXITCODE
3
```

---

## 12. 안전한 저장과 복구

### 12.1 원자적 교체: 고치다가 실패해도 원본은 그대로

`update`, `delete`, `import`, `recurring apply`, 예산 · 카테고리 변경은 파일 내용을 바꿔야 합니다. 원래 파일을 직접 고치다가 중간에 프로그램이 멈추면 파일이 반쯤 망가질 수 있어서, 아래 순서로 저장합니다 (`storage.rewrite_lines`).

```
1. 같은 폴더에 임시 파일(transactions-xxxx.tmp)을 만든다
2. 새 내용을 임시 파일에 끝까지 쓴다          ← 여기서 실패하면? → 임시 파일만 지움. 원본은 손대지 않음
3. os.replace(임시 파일, 원래 파일)           ← 이 순간 한 번에 바뀜 (중간 상태가 없음)
```

- 2번 도중에 오류가 나면 `except` 에서 임시 파일만 지우고 오류를 다시 알립니다. 원래 파일은 한 글자도 바뀌지 않습니다.
- `update` / `delete` 에서 **없는 id** 를 주면, 다 쓴 뒤 `keep()` 검사에서 걸려 교체하지 않고 임시 파일을 지웁니다. (종료 코드 3)
- 이 동작은 테스트 `test_rewrite_failure_keeps_original`, `test_missing_id_keeps_file_untouched` 로 확인했습니다.

`add` 는 파일 끝에 한 줄을 덧붙이기만 해서 기존 줄을 건드리지 않습니다.

### 12.2 백업: 실수로 지우거나 잘못 고쳤을 때를 대비

원자적 교체는 "저장하다가 망가지는 것"을 막지만, **사용자가 실수로 지운 것**은 막지 못합니다. 그래서 `backup` 명령으로 저장 파일 4개를 시각이 들어간 zip 으로 묶어 둘 수 있습니다. 큰 작업(import, 여러 건 삭제) 전에 백업해 두는 것을 권합니다.

### 12.3 백업으로 되돌리기 (복구 절차)

```powershell
# 1. 백업 목록 확인
ls data\backups

# 2. (선택) 지금 상태도 한 번 더 백업해 두기
python -m budget_app backup

# 3. 되돌릴 백업을 data 폴더에 풀기 (같은 이름의 파일을 덮어씀)
Expand-Archive data\backups\backup-20261231-211540.zip -DestinationPath data -Force

# 4. 확인
python -m budget_app list
```

실제로 거래 2건을 넣고 백업한 뒤 거래를 하나 더 넣고, 백업을 풀어서 되돌리면 `list` 에서 나중에 넣은 거래가 사라지고 백업 시점의 2건만 남는 것을 확인했습니다.

---

## 13. 사용한 Python 문법

| 문법 | 위치 | 쓴 이유 |
|---|---|---|
| **dataclass** | `models.py` 의 클래스 5개 | 데이터 모양을 한눈에 보이게 정의하고, `__init__` 을 직접 쓰지 않기 위해 |
| **제너레이터** | 13.1 표 참고 | 파일 전체를 한 번에 메모리에 올리지 않고 한 줄씩 처리하기 위해 |
| **데코레이터** | `decorators.py` | 오류 처리 · 로그 · 시간 측정을 명령 함수마다 반복해서 쓰지 않기 위해 |
| **타입 힌트** | 모든 함수 | 어떤 값을 받고 돌려주는지 코드로 드러내기 위해 |
| `Literal` | `TxType = Literal["income", "expense"]` | 거래 타입이 두 가지뿐임을 표시 |
| `@property` | `MonthlySummary.balance`, `budget_usage`, `is_over_budget` | 저장하지 않고 필요할 때 계산하는 값 |
| `heapq.nlargest` | `TransactionService.latest` | 최신 N개만 기억하면서 파일을 끝까지 읽기 위해 (전체 정렬 불필요) |
| `dataclasses.replace` | `TransactionService.update` | 원래 거래에서 바꿀 항목만 바꾼 새 거래 만들기 |
| `re` (정규식) | `storage.ID_PATTERN` | JSON 줄 전체를 해석하지 않고 id만 빠르게 찾기 (14장) |
| `calendar.monthrange` | `RecurringService.apply` | 그 달의 마지막 날짜 구하기 (월말 보정) |
| 사용자 정의 예외 | `errors.py` | 오류 종류마다 다른 종료 코드와 힌트를 주기 위해 |

### 13.1 제너레이터(`yield`)를 쓴 곳

| 함수 | 파일 | 하는 일 |
|---|---|---|
| `iter_lines(path)` | `storage.py` | 파일을 한 줄씩 읽어 (줄 번호, 내용)을 내어줌. 모든 읽기의 바탕 |
| `read_jsonl(path)` | `storage.py` | 한 줄씩 JSON 으로 해석해 dict 를 내어줌 |
| `read_records(path, build)` | `storage.py` | 한 줄씩 데이터 객체로 만들어 내어줌. 항목이 빠진 줄은 줄 번호와 함께 오류로 알림 |
| `read_csv(path)` | `storage.py` | CSV 를 한 줄씩 (줄 번호, 내용)으로 내어줌 |
| `TransactionRepository.iter_all()` | `storage.py` | 거래를 하나씩 `Transaction` 으로 내어줌 |
| `TransactionRepository.iter_month(month)` | `storage.py` | 한 달의 거래만 내어줌. 다른 달의 줄은 해석하지 않고 건너뜀 (14장의 summary · export 개선) |
| `TransactionService.iter_matching(condition)` | `services.py` | 검색 조건에 맞는 거래만 내어줌 |
| `CsvService._valid_rows(...)` | `services.py` | CSV 에서 올바른 줄만 거래로 만들어 내어줌 (틀린 줄은 이유를 기록하고 건너뜀) |

```python
def read_jsonl(path: Path) -> Iterator[dict[str, Any]]:
    """JSONL 파일을 한 줄씩 읽어 dict를 하나씩 내어준다 (제너레이터)."""
    for line_no, line in iter_lines(path):
        yield parse_line(path, line_no, line)    # 한 줄 건네주고, 다음 요청까지 기다린다
```

10만 건에서 `list -limit 10` 의 메모리 최고점은 **0.1 MB** 였습니다. 같은 데이터를 목록으로 한꺼번에 읽으면 **51.1 MB** 입니다. ([14장](#14-대량-데이터-성능-10만-건-측정과-개선) 측정)

### 13.2 데코레이터 3개의 역할 차이

| 데코레이터 | 한 줄 역할 | 감싸는 함수 | 오류가 나면 |
|---|---|---|---|
| `@handle_errors` | 예외를 `[오류]`/`[힌트]` 출력과 **종료 코드**로 바꾸는 맨 바깥 안전망 | `main()` | 잡아서 출력하고 종료 코드를 돌려줌 (여기서 끝) |
| `@log_command` | 명령의 **시작 · 끝 · 종료 코드**를 `app.log` 에 기록 | 각 `cmd_*` 함수 | 실패를 `WARNING` 으로 기록하고 **다시 던짐** (바깥이 처리하게) |
| `@timed` | 함수가 걸린 **시간(ms)** 을 기록 | 각 `cmd_*` 함수 | 성공 · 실패와 상관없이 `finally` 에서 기록 |

세 개를 나눈 이유는 **하는 일이 서로 다르기 때문**입니다. 오류를 사용자에게 어떻게 보여줄지(`handle_errors`)와, 개발자가 나중에 볼 기록을 남기는 일(`log_command`, `timed`)을 섞으면 한쪽을 바꿀 때 다른 쪽도 고쳐야 합니다. `log_command` 가 오류를 삼키지 않고 다시 던지는 것도 같은 이유입니다. 기록은 하되 출력과 종료 코드는 `handle_errors` 한 곳에서만 정합니다.

```python
@log_command      # 시작 · 종료와 종료 코드를 data/app.log 에 기록
@timed            # 실행 시간 기록
def cmd_list(args: argparse.Namespace) -> int:
    ...

@handle_errors    # [오류]/[힌트] 출력과 종료 코드 변환 (맨 바깥)
def main(argv: Sequence[str] | None = None) -> int:
    ...
```

`-verbose` 를 주면 로그가 화면에도 나옵니다.

```
> -verbose list -limit 1
[로그] 시작: list {'data_dir': './data', 'verbose': True, 'command': 'list', 'limit': 1}
ID        | 날짜       | 타입    | 카테고리 |     금액 | 메모        | 태그
----------+------------+---------+----------+----------+-------------+------
TX-000001 | 2024-02-03 | expense | food     | 30,000원 | 친구랑 저녁 | #meal
[로그] 실행 시간: cmd_list 0.14ms
[로그] 종료: list (종료 코드 0)
```

### 13.3 타입 힌트 예

```python
# 입력 검사: 글자를 받아 정리된 날짜 글자를 돌려준다
def parse_date(raw: str) -> str: ...

# 여러 값을 받아 Transaction 을 돌려준다
def add(self, date: str, tx_type: str, category: str,
        amount: int, memo: str, tags: list[str]) -> Transaction: ...

# 없을 수도 있으면 X | None
def get(self, tx_id: str) -> Transaction | None: ...

# 제너레이터는 Iterator[내어주는 값]
def iter_matching(self, condition: SearchFilter) -> Iterator[Transaction]: ...

# 데코레이터: 함수를 받아 같은 모양의 함수를 돌려준다
def handle_errors(func: Callable[..., int]) -> Callable[..., int]: ...

# dataclass 필드
@dataclass
class MonthlySummary:
    top_categories: list[tuple[str, int]]     # [("rent", 150000), ...]
    budget: int | None = None                 # 예산이 없으면 None
```

---

## 14. 대량 데이터 성능: 10만 건 측정과 개선

### 14.1 측정 방법

- `tools/benchmark.py` 가 임시 폴더에 가짜 거래 **10만 건**(2021~2024년, 13.2 MB)을 만들고, 각 작업을 **3번 실행해 중앙값**을 잽니다. 실제 `data` 폴더는 건드리지 않습니다.
- 측정 환경: Linux 클라우드 환경, Python 3.13. 컴퓨터마다 숫자는 다르지만 **비율과 경향**은 같습니다. 내 컴퓨터에서는 `python tools/benchmark.py` 로 다시 잴 수 있습니다.
- 표의 시간은 기능 자체의 시간이고, 명령어로 실행하면 Python 시작 시간(수십 ms)이 더해집니다.

### 14.2 병목 찾기: 개선 전 측정

| 작업 | 1,000건 | 10,000건 | 100,000건 |
|---|---:|---:|---:|
| list -limit 10 | 3.8 ms | 36.3 ms | 351.6 ms |
| search -q 친구 -tag friend | 3.7 ms | 36.8 ms | 290.9 ms |
| summary -month 2023-06 | 3.7 ms | 35.1 ms | 328.0 ms |
| add 1건 | 3.5 ms | 52.5 ms | 365.1 ms |
| **update 1건** | 16.5 ms | 150.8 ms | **1,458.4 ms** |
| **delete 1건** (add 1건 포함) | 20.7 ms | 216.0 ms | **1,887.4 ms** |
| export -month 2023-06 | 4.2 ms | 37.2 ms | 446.2 ms |
| **import 10건** | 16.6 ms | 138.3 ms | **1,389.9 ms** |

**발견한 것**

1. **모든 작업이 데이터 양에 거의 정비례(데이터 10배 → 시간 약 10배)로 느려집니다.** JSONL 에는 목차(인덱스)가 없어서, 어떤 명령이든 파일을 처음부터 끝까지 한 번 읽어야 하기 때문입니다. 10만 줄을 한 번 읽고 해석하는 데 약 0.35초가 걸렸습니다.
2. **`add` 한 건도 0.37초.** 새 id 를 만드는 `next_id()` 가 가장 큰 번호를 찾으려고 10만 줄을 **전부 JSON 해석 + `Transaction` 객체로 만들기** 때문이었습니다. 필요한 건 id 하나뿐인데요.
3. **`update` · `delete` · `import` 가 가장 느림 (1.4 ~ 1.9초).** 거래 1건을 바꾸려고
   - ① `get()` 으로 찾을 때 한 번,
   - ② 다시 쓸 때 10만 줄을 **모두 해석 → 객체 → 다시 JSON 글자로** 바꾸면서 한 번,

   파일을 두 번 훑고, **바뀌지 않는 99,999줄까지** 해석 · 재생성하고 있었습니다. `import` 도 10건을 넣으려고 기존 10만 줄을 전부 해석 · 재생성했습니다.
4. **summary · export 는 한 달치만 필요한데** 4년치 10만 줄을 전부 해석했습니다.

### 14.3 개선 방법

| 병목 | 개선 | 바꾼 곳 |
|---|---|---|
| id 하나를 위해 줄 전체 해석 | 정규식 `"id"\s*:\s*"..."` 로 **id 부분만** 꺼냄 (`line_id`). 메모 안의 `"` 는 JSON 에서 `\"` 로 저장되므로 헷갈리지 않음 | `storage.next_id`, `get` |
| update · delete 가 파일을 두 번 훑음 | **한 번만** 훑으면서 id 가 같은 줄만 바꾸거나 빼고, 끝까지 못 찾으면 교체하지 않음 (`_rewrite_one`) | `storage.update`, `delete` |
| 바뀌지 않는 줄까지 해석 · 재생성 | 바뀌지 않는 줄은 **글자 그대로 복사** (`rewrite_lines`) | `storage.update`, `delete`, `add_many` |
| 한 달치를 위해 전체 해석 | 정규식으로 **날짜 부분만** 먼저 보고, 다른 달인 것이 확실한 줄은 해석하지 않고 건너뜀 (`iter_month`). 날짜를 찾을 수 없는 줄은 건너뛰지 않고 해석해서, 망가진 줄이면 오류로 알림 ([트러블슈팅 3](#트러블슈팅-3-빨라졌지만-합계가-틀릴-수-있었던-코드)) | `storage.iter_month`, `services.summarize`, `iter_matching`(export) |

원자적 교체(임시 파일 → `os.replace`)는 그대로 지켰고, 화면(`cli.py`)은 바꾸지 않았습니다.

### 14.4 개선 결과 (100,000건, 같은 환경에서 전후 측정)

| 작업 | 개선 전 | 개선 후 | 빨라진 정도 |
|---|---:|---:|---:|
| **update 1건** | 1,458.4 ms | 138.5 ms | **10.5배** |
| **import 10건** | 1,389.9 ms | 174.6 ms | **8.0배** |
| **summary -month** | 328.0 ms | 69.0 ms | **4.8배** |
| **delete 1건** (add 1건 포함) | 1,887.4 ms | 294.6 ms | **6.4배** |
| **export -month** | 446.2 ms | 89.3 ms | **5.0배** |
| **add 1건** | 365.1 ms | 74.2 ms | **4.9배** |
| list -limit 10 | 351.6 ms | 369.7 ms | 변화 없음 (측정 오차 범위) |
| search -q -tag | 290.9 ms | 290.9 ms | 변화 없음 |

측정할 때마다 숫자는 조금씩 달라집니다. 같은 환경에서 10만 건을 한 번 더 쟀을 때는 update 8.6배, import 7.2배, summary 3.8배였습니다. 정확한 배수보다 **쓰기 작업이 1초 넘게 걸리다가 0.2초 안팎으로 줄었다**는 점이 중요합니다.

| 메모리 최고점 (100,000건) | 값 |
|---|---:|
| `list -limit 10` (제너레이터 + `heapq.nlargest`) | **0.1 MB** |
| 전체를 목록으로 읽을 때 (비교용) | 51.1 MB |

### 14.5 남은 한계와 다음 단계

- **list · search 는 여전히 전체를 읽습니다 (10만 건 약 0.35초).** "가장 최근 10건"이나 "메모에 '친구'가 든 거래"는 모든 줄을 봐야 알 수 있기 때문입니다. 거래가 날짜순으로 저장된다는 보장이 없어서(과거 날짜로 add 가능) 파일 끝부분만 읽을 수도 없습니다.
- 지금처럼 정비례한다면 **100만 건**(약 130 MB)에서는 list · search 가 약 3.5초로 예상됩니다. 이 정도가 되면 파일 방식의 한계이므로, **SQLite**(`sqlite3`, 표준 라이브러리)로 바꾸고 `date`, `category` 에 **인덱스**를 만드는 것이 다음 단계입니다. 인덱스가 있으면 전체를 읽지 않고 필요한 줄로 바로 갈 수 있습니다.
- 저장은 `storage.py` 계층에만 모여 있어서, SQLite 로 바꿀 때도 `TransactionRepository` 만 새로 만들면 되고 서비스 · 화면은 그대로 쓸 수 있습니다.

---

## 15. 테스트

```powershell
python -m unittest discover tests -v
```

```
Ran 25 tests in 0.205s

OK
```

> `tests` 폴더를 지정해야 합니다. 그냥 `python -m unittest` 로 실행하면 테스트를 찾지 못해 0개가 됩니다. `tests` 폴더에 `__init__.py` 가 없어서 기본 탐색이 그 안까지 들어가지 않기 때문입니다.

| 구분 | 테스트 | 확인한 것 |
|---|---|---|
| 입력 검사 | `test_date`, `test_amount`, `test_tags`, `test_display_width` | 실제 있는 날짜만, 1 이상 금액만, 태그 중복 제거, 한글 2칸 |
| 저장 | `test_first_run`, `test_broken_file`, `test_rewrite_failure_keeps_original` | 첫 실행 파일 생성, 망가진 파일 안내, 저장 실패 시 원본 유지 |
| add | `test_add_retries`, `test_add_cancel` | 틀리면 다시 묻기, 취소하면 저장 안 함 |
| 조회 · 검색 | `test_list_order_and_limit`, `test_search` | 최신순 · 개수, 모든 조건 |
| 수정 · 삭제 | `test_update_and_delete`, `test_category_in_use` | 없는 id 오류, 사용 중 카테고리 삭제 막기 |
| 요약 · 예산 | `test_summary_and_budget` | 합계, 사용률, 초과 경고, 데이터 없음 |
| CSV | `test_export_and_import`, `test_import_skips_wrong_rows` | 왕복, 잘못된 줄 건너뛰기 |
| 보너스 | `test_backup`, `test_recurring` | 백업 파일 생성, 월말 보정 · 같은 달 중복 방지 |
| **성능 개선** | `test_month_text_in_memo_is_not_counted` | 메모에 `2024-03` 이 든 2월 거래가 3월 요약 · 내보내기에 섞이지 않음 |
| **성능 개선** | `test_missing_id_keeps_file_untouched` | 없는 id 를 update · delete 해도 파일이 바이트 단위로 그대로, 임시 파일도 안 남음 |
| **성능 개선** | `test_quote_in_memo_does_not_confuse_id` | 메모에 `"id": "TX-000002"` 글자가 있어도 정확한 거래를 찾고 고침 |
| **데이터 안전** | `test_damaged_line_is_never_ignored` | 깨진 줄 · 항목이 빠진 줄을 `list` 와 `summary` 가 모두 오류로 알림 |
| **데이터 안전** | `test_wrong_encoding` | UTF-8이 아니면 원인 안내, 메모장의 BOM은 읽음 |
| **데이터 안전** | `test_export_failure_keeps_old_csv` | 내보내기가 실패하면 원래 CSV 유지, 임시 파일도 안 남음 |
| **데이터 안전** | `test_category_used_by_recurring` | 반복 내역이 쓰는 카테고리 삭제 막기 |

테스트는 임시 폴더를 써서 실제 `data` 폴더를 건드리지 않습니다.

---

## 16. 개발 과정

| 단계 | 한 일 | 커밋 |
|---|---|---|
| 0 | 프로젝트 폴더, `.gitignore` | `dc29cf7` `Chore: 프로젝트 초기 설정 (.gitignore)` |
| 1 | 명령어 뼈대와 명령별 `-help` | `b0d9ecb` `Feat: CLI 골격과 명령별 -help 추가` |
| 2 | 데이터 모델 (dataclass + 타입 힌트) | `1dc5ee6` `Feat: Transaction, Budget, Category 데이터 모델 정의` |
| 3 | JSONL 저장소 (제너레이터, 원자적 교체, 파일 자동 생성) | `4b79475` `Feat: JSONL 저장소 구현` |
| 4 | 데코레이터로 오류 처리 · 로그 · 시간 측정, 종료 코드 | `5cb72f2` `Feat: 데코레이터로 예외 처리·실행 로그·시간 측정 분리` |
| 5 | category add / list / remove | `15fd5b3` `Feat: category add/list/remove 구현` |
| 6 | add (대화형, 입력 검증, 다시 묻기) | `aa1d7ef` `Feat: add 대화형 거래 추가 + 입력 검증 및 재입력` |
| 7 | list (최신순, `-limit`) | `e3b81dc` `Feat: list 최신순 조회 + -limit 개수 제한` |
| 8 | update / delete | `7d7ce98` `Feat: update/delete 구현` |
| 9 | search | `3ff2344` `Feat: search 조건 검색` |
| 10 | budget / summary | `1761437` `Feat: budget set/show + summary 월별 요약` |
| 11 | import / export CSV | `43949e8` `Feat: import/export CSV 구현` |
| 12 | 보너스: 표 정렬, backup, recurring | `cfd882a` `Feat: 표 정렬 출력 + backup`, `6eb0b4b` `Feat: recurring 반복 내역` |
| 13 | unittest 테스트 18개 | `df02dc1` `Test: unittest 자동 테스트 18개 추가` |
| 14 | README | `ca7c972` `Docs: README 작성` |
| 15 | 평가 피드백: 10만 건 측정, 병목 개선, 테스트 3개 추가 | `3bd33f0` `Refactor: 10만 건 성능 개선 (변경 없는 줄 그대로 복사, id만 빠르게 찾기)` |
| 16 | 평가 피드백: README 보강 (JSONL vs CSV, 성능, 예시) | `0861f28` `Docs: 평가 피드백 반영` |
| 17 | 최종 점검: 망가진 줄을 조용히 빼던 문제 수정, 테스트 4개 추가 | `Fix: 망가진 저장 줄 감지, export 원본 보호, 반복 내역이 쓰는 카테고리 삭제 방지` |
| 18 | README에 실행 화면 추가, 성능 다시 측정 | `Docs: 실행 화면 추가 및 성능 수치 갱신` |

---

## 17. 트러블슈팅

과제의 핵심 개념(제너레이터, 데코레이터 · 오류 처리, 데이터 안전, 성능)을 직접 확인하게 된 사건만 정리했습니다.

### 트러블슈팅 1: 망가진 줄을 넣었는데 오류가 나지 않음 (제너레이터)

| 단계 | 내용 |
|---|---|
| **문제** | 오류 처리를 확인하려고 `categories.jsonl` 맨 아래에 일부러 망가진 줄을 넣었는데, 오류 없이 실행됨 |
| **원인** | 기본 카테고리가 있는지 확인하는 `ensure_defaults` 는 `any(True for _ in read_jsonl(...))` 로 검사함. `read_jsonl` 이 제너레이터라서 `any()` 가 첫 줄을 받는 순간 멈추고, 맨 아래 줄까지 읽지 않았음 |
| **해결** | 망가진 줄을 1번째 줄로 옮기자 `[오류] categories.jsonl 1번째 줄을 읽을 수 없습니다.` 와 종료 코드 4 확인 |
| **배운 점** | 제너레이터는 필요한 만큼만 읽고 멈춘다는 것을 직접 확인했다. 파일 전체를 읽지 않아도 되는 검사는 이 성질 덕분에 빠르게 끝난다 |

### 트러블슈팅 2: 데코레이터 안전망이 잡는 오류와 잡지 못하는 오류

| 단계 | 내용 |
|---|---|
| **문제 ①** | `category list` 실행 시 `[오류] 예상하지 못한 문제가 발생했습니다: 'NoneType' object has no attribute 'list_with_usage'` |
| **원인 ①** | `CategoryService.from_data_dir` 의 `return cls(...)` 줄이 빠져서 `None` 이 돌아옴 |
| **결과 ①** | 예상하지 못한 오류였지만 `handle_errors` 의 마지막 `except Exception` 안전망이 잡아서, 스택 트레이스 대신 `[오류]` / `[힌트]` 한 줄로 나옴 (종료 코드 1). `return` 줄을 복구해 해결 |
| **문제 ②** | 코드를 붙여 넣다가 `"""` 설명 문장이 잘리자, 실행하자마자 `SyntaxError` 와 긴 스택 트레이스가 나옴 |
| **원인 ②** | 문법 오류는 파일을 **불러오는 순간** 생김. `handle_errors` 는 `main()` 이 **실행될 때** 감싸는 데코레이터라서, 그보다 먼저 생긴 오류는 잡을 수 없음 |
| **배운 점** | 데코레이터는 함수가 실행될 때만 동작한다. 실행 중 오류는 안전망으로 막을 수 있지만, 문법 오류는 실행 전에 직접 고쳐야 한다 |

### 트러블슈팅 3: 빨라졌지만 합계가 틀릴 수 있었던 코드

| 단계 | 내용 |
|---|---|
| **문제** | 성능을 개선한 뒤 거래 파일의 한 줄을 일부러 망가뜨리자, `list` 는 오류를 알렸지만 `summary` 는 그 거래를 뺀 합계를 정상처럼 보여 줌. 총 지출 171,500원이 **159,500원**으로 나옴 |
| **원인** | `summary` 를 빠르게 하려고 `2024-03` 글자가 없는 줄은 무조건 건너뛰었음. 날짜 부분이 깨진 줄에는 그 글자가 없어서, 망가진 줄이라는 사실도 모른 채 지나감 |
| **해결** | 날짜를 읽을 수 있고 **다른 달인 것이 확실할 때만** 건너뛰도록 수정. 날짜를 찾을 수 없는 줄은 해석해서 오류로 알림. 같은 상황을 `test_damaged_line_is_never_ignored` 로 확인 |
| **결과** | 검사를 더해도 `summary` 는 개선 전보다 4.8배 빠름 |
| **배운 점** | 오류가 나는 것보다 **틀린 답을 맞는 것처럼 보여 주는 것**이 더 위험하다. 테스트 21개를 모두 통과한 코드에도 확인하지 않은 상황은 남아 있을 수 있다 |

### 트러블슈팅 4: 10만 건에서 거래 1건 수정에 1.5초 (성능)

| 단계 | 내용 |
|---|---|
| **문제** | 평가에서 "10만 건 병목 근거가 없다"는 피드백을 받고 측정해 보니, `update` 1건이 1.5초, `import` 10건이 1.4초로 다른 작업보다 약 4배 느림 |
| **원인** | 1건을 바꾸려고 파일을 두 번 훑고, 바뀌지 않는 99,999줄까지 JSON 해석 → 객체 → 다시 JSON 으로 만들고 있었음 |
| **해결** | 바뀌지 않는 줄은 글자 그대로 복사하고, id 는 정규식으로만 꺼내고, 한 번만 훑도록 수정 → `update` 139 ms (10.5배), `import` 175 ms (8.0배) |
| **배운 점** | "느릴 것 같다"가 아니라 **재 봐야** 어디가 느린지 안다. 데이터 양을 1천 · 1만 · 10만으로 바꿔 보니 모든 작업이 정비례로 느려지는 것도 확인했고, 그래서 다음 단계(SQLite + 인덱스)가 왜 필요한지 설명할 수 있게 됐다 |

---

## 18. 평가 피드백 반영 내역

1차 평가(88점)에서 받은 피드백을 다음과 같이 반영했습니다.

| # | 결과 | 피드백 (보완 요청) | 반영 | 위치 |
|---|---|---|---|---|
| **14** | **FAIL** | JSONL vs CSV 장단점과 선택 근거를 비교 | 같은 거래를 두 형식으로 비교, 8개 기준 비교표, 10만 건 실측(크기 13.2 vs 5.5 MB, 읽기 383 vs 321 ms), "프로그램 파일은 JSONL · 주고받는 파일은 CSV" 선택 근거 | [7장](#7-저장-형식-선택-jsonl-vs-csv) |
| **15** | **FAIL** | 10만 건에서 느려지는 지점과 개선 효과를 수치로 | `tools/benchmark.py` 작성, 1천 · 1만 · 10만 건 측정, 병목 4가지 분석, **코드 개선** 후 전후 비교 (update 10.5배, import 8.0배, summary 4.8배 등), 남은 한계와 SQLite 전환 기준 | [14장](#14-대량-데이터-성능-10만-건-측정과-개선), `storage.py`, `services.py` (**코드 수정**) |
| 1 | PASS | 명령별 입력 · 출력 예시 보강 | 모든 명령에 정상 · 오류 예시 추가 (search 6개, update 5개, category 6개 등) | [8장](#8-명령어-사용법과-예시) |
| 2 | PASS | 초기 실행 후 재실행 예시 | 첫 실행 → 두 번째 실행 → 종료 후 다시 실행 흐름 추가 | [6.3](#63-처음-실행--다시-실행-복원-흐름) |
| 3 | PASS | 사용 중 / 마지막 카테고리 차단 문장을 앞에 | category 절 맨 앞에 "삭제 제한 규칙" 3가지와 이유 배치 | [8.6](#86-category-카테고리-관리) |
| 4 | PASS | set / show / summary 예시를 한 달 더 | 2월 예산 set · 재설정 · show, summary 예시 4개 (초과 · 정상 · `-top` · 데이터 없음) | [8.7](#87-budget-월-예산-set--show), [8.8](#88-summary-월별-요약) |
| 5 | PASS | 인코딩 · 헤더 · 컬럼을 한 문단에 | UTF-8 · 제목 줄 · `CSV_COLUMNS` · BOM · 필수 칸을 한 문단과 표로 정리 | [9.1](#91-csv-형식-인코딩--제목-줄--칸) |
| 6 | PASS | 입력 오류와 파일 오류 예시를 각각 | 입력 오류 3개, 파일 오류 2개 예시 분리 | [11.2](#112-오류-메시지-형식) |
| 7 | PASS | 명령별 종료 코드 표 구체화 | 종료 코드마다 실제로 나오는 명령 예시를 표로 정리 | [11.3](#113-종료-코드와-실제로-나오는-경우) |
| 8 | PASS | 각 모듈이 하지 않는 일 | 계층표에 "하지 않는 일" 칸, add 의 계층 흐름 예시 추가 | [5.1](#51-계층을-나눈-기준) |
| 9 | PASS | 각 클래스 역할 한 줄씩 | 데이터 클래스 5개 역할 표 | [5.2](#52-데이터-클래스-modelspy) |
| 10 | PASS | 실패 시 원본 유지와 복구 절차 | 원자적 교체 3단계 그림, 백업의 역할, 백업으로 되돌리는 PowerShell 절차와 확인 결과 | [12장](#12-안전한-저장과-복구) |
| 11 | PASS | `yield` 구현 지점 명시 | 제너레이터 함수 8개 위치 표, `read_jsonl` 코드, 메모리 실측 (0.1 vs 51.1 MB) | [13.1](#131-제너레이터yield를-쓴-곳) |
| 12 | PASS | 데코레이터 역할 차이 | 3개 데코레이터의 역할 · 감싸는 함수 · 오류 처리 방식 표와 나눈 이유 | [13.2](#132-데코레이터-3개의-역할-차이) |
| 13 | PASS | 함수 시그니처 예시 | 타입 힌트 예 6가지 (`X \| None`, `Iterator`, `Callable`, dataclass 필드 등) | [13.3](#133-타입-힌트-예) |
| 16 | PASS | 부분 성공과 원자적 저장 흐름 | import 정책 표 (줄 오류 → 건너뜀 / 파일 오류 → 중단 / 저장 실패 → 롤백) | [9.2](#92-import-가져오기-부분-성공--원자적-저장) |

---

## 19. 배운 점과 향후 개선

### 19.1 배운 점

#### 화면 뒤에서 일하는 코드

지난 포트폴리오 과제는 눈에 보이는 화면을 만드는 일이었다면, 이번에는 까만 터미널 창 하나가 전부였습니다. 처음에는 보여줄 것이 없어서 막막했는데, 만들다 보니 오히려 화면 뒤에서 데이터가 어떻게 저장되고 검사되는지가 더 잘 보였습니다.

#### 나누어 두니 보이는 것

모델, 저장소, 서비스, CLI로 파일을 나눈 것이 처음에는 번거로워 보였습니다. 그런데 기능이 늘어날수록 "이건 검사 문제니까 `services.py`", "이건 파일 문제니까 `storage.py`" 하고 고칠 곳이 바로 떠올랐습니다. 평가 피드백을 받고 성능을 고칠 때도 `storage.py` 와 `services.py` 일부만 손보면 됐고, 화면 코드는 한 줄도 건드리지 않았습니다. 나누는 것은 지금의 편함보다 나중의 나를 위한 일이라는 걸 알게 됐습니다.

#### 실패도 설계하는 것

이번 과제에서 가장 많이 신경 쓴 것은 잘 될 때가 아니라 잘못될 때였습니다. 날짜를 틀리게 쓰거나, 없는 id를 찾거나, 파일이 망가졌을 때 사용자가 무엇을 해야 하는지 알려 주는 일입니다. `[오류]` 다음 줄에 `[힌트]` 한 줄을 붙이는 것만으로 프로그램이 훨씬 친절해진다는 걸 느꼈습니다.

#### 재 봐야 아는 것

"10만 건이면 느리지 않을까?"라는 질문에 처음에는 대답할 수 없었습니다. 직접 10만 건을 만들어 재 보니, 거래 한 건을 고치는 데 1.5초가 걸리고 있었습니다. 원인은 바뀌지도 않는 99,999줄을 하나하나 다시 만들고 있던 것이었습니다. 그 줄들을 그대로 복사하게 바꾸자 10배 빨라졌습니다. 숫자를 재 보기 전에는 보이지 않던 것이 숫자를 재니 바로 보였고, 이제는 "어디까지가 파일 방식의 한계이고, 언제 데이터베이스로 넘어가야 하는지"도 근거를 들어 말할 수 있게 됐습니다.

#### 빠른 것보다 먼저인 것

속도를 높이고 뿌듯해하던 코드에서, 망가진 한 줄을 말없이 빼고 합계를 내는 문제를 찾았습니다. 화면은 아무 일 없다는 듯 깔끔했지만 숫자는 틀려 있었습니다. 용돈 기입장은 빠르기 전에 믿을 수 있어야 한다는 것을, 그 조용한 숫자 앞에서 다시 배웠습니다.

#### 남아 있던 것

과제를 하던 중 바탕화면의 폴더가 통째로 사라진 날이 있었습니다. 찍어 둔 화면은 잃었지만, 단계마다 GitHub에 올려 둔 코드는 그대로 남아 있었습니다. 데이터를 안전하게 지키는 프로그램을 만들면서, 지켜 둔다는 말의 뜻을 직접 겪었습니다. 용돈 기입장의 한 줄도 누군가에게는 친구와 먹은 저녁이고 한 달을 버틴 월급이라서, 쉽게 잃어버리지 않게 만들고 싶었습니다.

### 19.2 향후 개선

| 항목 | 현재 | 개선 방향 |
|---|---|---|
| 대량 데이터 | 10만 건에서 list · search 약 0.35초, 100만 건이면 약 3.5초 예상 | SQLite(`sqlite3`) + `date` · `category` 인덱스. `TransactionRepository` 만 교체 |
| 정렬 | 최신순 고정 | `-sort amount` 처럼 금액순 정렬 옵션 |
| 백업 복원 | PowerShell 로 zip 을 직접 풀어야 함 | `restore` 명령으로 백업 zip 에서 되돌리기 |
| 통계 | 한 달 요약 | 여러 달 지출 추이 비교 |

---

## 🔒 보안

- `data/` 폴더(개인 용돈 기록, 백업 파일 포함)와 내보낸 CSV는 `.gitignore` 로 업로드하지 않습니다. (`samples/` 의 연습용 CSV만 예외)
- 스크린샷의 이메일 주소와 사용자 폴더 경로는 마스킹합니다.
- 비밀번호, 토큰 같은 민감한 정보는 다루지 않습니다.
