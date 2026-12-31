# 💰 나만의 용돈 기입장 (Python 콘솔 앱)

수입과 지출을 기록하고, 월별로 정리하고, 예산을 관리하는 콘솔 프로그램입니다.
Python 표준 라이브러리만 사용했고, 데이터는 JSONL 파일에 저장합니다.

## 목차

1. [프로젝트 개요](#1-프로젝트-개요)
2. [실행 환경](#2-실행-환경)
3. [실행 방법](#3-실행-방법)
4. [수행 체크리스트](#4-수행-체크리스트)
5. [파일 구조](#5-파일-구조)
6. [데이터 저장 위치와 형식](#6-데이터-저장-위치와-형식)
7. [명령어 사용법과 예시](#7-명령어-사용법과-예시)
8. [CSV 형식](#8-csv-형식)
9. [보너스: backup · recurring · 표 정렬](#9-보너스-backup--recurring--표-정렬)
10. [입력 검증과 오류 처리](#10-입력-검증과-오류-처리)
11. [사용한 Python 문법](#11-사용한-python-문법)
12. [테스트](#12-테스트)
13. [개발 과정](#13-개발-과정)
14. [트러블슈팅](#14-트러블슈팅)
15. [배운 점과 향후 개선](#15-배운-점과-향후-개선)

---

## 1. 프로젝트 개요

**미션 목표:** 명령어로 거래를 추가 · 조회 · 검색 · 수정 · 삭제하고, 월별 요약과 예산을 관리하는 콘솔 앱을 만든다. 데이터 모델, 파일 저장, 입력 검증, 오류 처리를 계층별로 나누어 설계한다.

| 영역 | 한 일 |
|---|---|
| 명령어 | `add`, `list`, `search`, `summary`, `budget`, `category`, `update`, `delete`, `import`, `export` (필수 10개) + `backup`, `recurring` (보너스) |
| 옵션 | 대시 하나 형식(`-limit`, `-month`), 모든 명령어에 `-help` |
| 저장 | `./data` 폴더의 JSONL 파일, `-data-dir` 로 폴더 변경 |
| 검증 | 날짜 · 월 · 타입 · 카테고리 · 금액 · 태그 검사, 대화형 입력은 틀리면 다시 묻기 |
| 오류 | `[오류] 원인` / `[힌트] 해결 방법` 형식, 스택 트레이스 없음, 오류 종류별 종료 코드 |
| 문법 | dataclass, 제너레이터, 데코레이터, 타입 힌트, 모듈 8개로 분리 |
| 테스트 | `unittest` 테스트 18개 |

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
```

`budget_app` 폴더 안의 `__main__.py` 덕분에 `python -m budget_app` 으로 실행합니다.

**공통 옵션** (명령어 앞에 씁니다)

| 옵션 | 뜻 | 예 |
|---|---|---|
| `-help` | 사용 방법 보기 | `python -m budget_app list -help` |
| `-data-dir` | 데이터 폴더 바꾸기 (기본 `./data`) | `python -m budget_app -data-dir D:\my_data list` |
| `-verbose` | 실행 로그와 실행 시간을 화면에도 표시 | `python -m budget_app -verbose list` |

종료 코드는 PowerShell에서 `echo $LASTEXITCODE` 로 확인할 수 있습니다.

---

## 4. 수행 체크리스트

- [x] 명령어 10개: add, list, search, summary, budget, category, update, delete, import, export
- [x] 대시 하나 옵션, 모든 명령어 `-help`
- [x] JSONL 파일 저장, 첫 실행 시 자동 생성, `-data-dir`
- [x] 대화형 add + 입력이 틀리면 다시 묻기
- [x] list 최신순 + `-limit`
- [x] search 조건 6가지 (`-from`, `-to`, `-category`, `-type`, `-q`, `-tag`)
- [x] update(바꿀 항목만 옵션으로) · delete, 원자적 파일 교체
- [x] budget set / show, summary (총수입 · 총지출 · 잔액 · 지출 TOP N · 예산 사용률 · 초과 경고)
- [x] import / export CSV (UTF-8, 제목 줄)
- [x] `[오류]` / `[힌트]` 메시지, 스택 트레이스 없음, 종료 코드 (성공 0, 오류 1 · 2 · 3 · 4 · 130)
- [x] dataclass, 제너레이터, 데코레이터, 타입 힌트, 모듈 3개 이상
- [x] 표준 라이브러리만 사용
- [x] 보너스: backup, recurring(반복 내역), 표 정렬 출력
- [x] unittest 테스트 18개

---

## 5. 파일 구조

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
│   └── test_budget_app.py   # unittest 테스트 18개
├── samples/
│   └── import.csv       # import 연습용 CSV (일부러 잘못된 줄 2개 포함)
├── data/                # 실행하면 자동으로 생김 (.gitignore 로 업로드 제외)
└── README.md
```

### 계층을 나눈 기준

| 계층 | 파일 | 맡은 일 | 하지 않는 일 |
|---|---|---|---|
| CLI | `cli.py` | 명령어와 옵션 해석, 입력 받기, 결과 출력 | 규칙 판단, 파일 접근 |
| 출력 모양 | `formatter.py` | 거래를 화면에 보여줄 글자로 만들기 | `print`, 계산 |
| 서비스 | `services.py` | 검증 규칙, 검색 · 요약 계산 | 화면 출력(`print`) |
| 저장소 | `storage.py` | JSONL · CSV 읽기 · 쓰기, 백업 | 입력값이 맞는지 판단 |
| 모델 | `models.py` | 데이터 모양 정의 | 검증, 저장 |

화면 출력은 `cli.py`, 규칙은 `services.py`, 파일은 `storage.py` 에만 두어서, 예를 들어 저장 방식을 바꾸더라도 `storage.py` 만 고치면 되도록 했습니다.

---

## 6. 데이터 저장 위치와 형식

기본 위치는 실행한 폴더 아래의 `./data` 이고, `-data-dir` 로 바꿀 수 있습니다. 처음 실행하면 폴더와 파일이 자동으로 만들어집니다.

```
[안내] 데이터 폴더를 만들었습니다: data
[안내] 저장 파일을 만들었습니다: data\transactions.jsonl
[안내] 저장 파일을 만들었습니다: data\categories.jsonl
[안내] 저장 파일을 만들었습니다: data\budgets.jsonl
[안내] 저장 파일을 만들었습니다: data\recurring.jsonl
[안내] 기본 카테고리를 만들었습니다: food, transport, rent, salary, etc
```

| 파일 | 내용 | 한 줄 예시 |
|---|---|---|
| `transactions.jsonl` | 거래 | `{"id": "TX-000001", "type": "expense", "date": "2024-02-03", "amount": 30000, "category": "food", "memo": "친구랑 저녁", "tags": ["meal"]}` |
| `categories.jsonl` | 카테고리 | `{"name": "food"}` |
| `budgets.jsonl` | 월 예산 | `{"month": "2024-01", "amount": 120000}` |
| `recurring.jsonl` | 반복 내역 (보너스) | `{"id": "RC-001", "type": "expense", "day": 31, "amount": 150000, "category": "rent", "memo": "월세", "applied": ["2024-02"]}` |
| `app.log` | 실행 로그 | `2026-12-31 21:15:45 [INFO] 종료: recurring (종료 코드 0)` |
| `backups/` | 백업 zip (보너스) | `backup-20261231-211540.zip` |

**JSONL** 은 한 줄에 JSON 하나를 적는 형식입니다. 새 거래는 파일 끝에 한 줄만 덧붙이면 되고, 읽을 때도 한 줄씩 읽을 수 있습니다.

**거래 필드**

| 필드 | 타입 | 규칙 |
|---|---|---|
| `id` | 문자열 | `TX-` + 6자리 번호, 자동 생성. 지운 번호는 다시 쓰지 않음 |
| `type` | 문자열 | `income`(수입) 또는 `expense`(지출) |
| `date` | 문자열 | `YYYY-MM-DD`, 실제로 있는 날짜 |
| `amount` | 정수 | 1 이상의 원 단위 정수 |
| `category` | 문자열 | 등록된 카테고리 |
| `memo` | 문자열 | 선택 |
| `tags` | 문자열 목록 | 선택, 소문자, 중복 제거 |

---

## 7. 명령어 사용법과 예시

### 7.1 add: 거래 추가 (대화형)

```
> python -m budget_app add
날짜 (YYYY-MM-DD, 엔터 = 2026-12-31): 2024-02-03
타입 (income/expense): expense
등록된 카테고리: food, transport, rent, salary, etc
카테고리: food
금액 (원): 30000
메모 (없으면 엔터): 친구랑 저녁
태그 (쉼표로 구분, 없으면 엔터): meal, friend, meal
[저장 완료] id=TX-000003
```

입력이 틀리면 그 항목만 다시 묻습니다.

```
날짜 (YYYY-MM-DD, 엔터 = 2026-12-31): 2024-13-01
[오류] '2024-13-01'은(는) 올바른 날짜가 아닙니다.
[힌트] YYYY-MM-DD 형식으로, 실제로 있는 날짜를 입력하세요. 예: 2024-01-25
날짜 (YYYY-MM-DD, 엔터 = 2026-12-31): 2024-01-05
타입 (income/expense): spend
[오류] 'spend'은(는) 거래 타입으로 쓸 수 없습니다.
[힌트] income(수입) 또는 expense(지출) 중 하나를 입력하세요.
...
금액 (원): -5
[오류] 금액은 1원 이상이어야 합니다.
[힌트] 빼기 기호 없이 입력하세요. 예: 15000
```

입력 중 `Ctrl+C` 를 누르면 아무것도 저장하지 않고 종료 코드 130으로 끝납니다.

```
[중단] 입력을 취소했습니다. 저장된 내용은 없습니다.
```

### 7.2 list: 최신순 목록

```
> python -m budget_app list
ID        | 날짜       | 타입    | 카테고리 |        금액 | 메모        | 태그
----------+------------+---------+----------+-------------+-------------+--------------
TX-000003 | 2024-02-03 | expense | food     |    30,000원 | 친구랑 저녁 | #meal #friend
TX-000001 | 2024-01-25 | income  | salary   | 3,000,000원 | 월급        |
TX-000002 | 2024-01-05 | expense | rent     |   150,000원 | 월세        |
```

| 옵션 | 뜻 | 기본값 |
|---|---|---|
| `-limit` | 보여줄 개수 (1 이상) | 10 |

날짜가 늦은 순서로, 날짜가 같으면 나중에 등록한 순서로 보여줍니다.

### 7.3 search: 조건 검색

```
> python -m budget_app search -from 2024-01-01 -to 2024-01-31
ID        | 날짜       | 타입    | 카테고리 |        금액 | 메모 | 태그
----------+------------+---------+----------+-------------+------+-----
TX-000001 | 2024-01-25 | income  | salary   | 3,000,000원 | 월급 |
TX-000002 | 2024-01-05 | expense | rent     |   150,000원 | 월세 |
[검색 완료] 2건
```

| 옵션 | 뜻 | 예 |
|---|---|---|
| `-from` / `-to` | 기간 (해당 날짜 포함) | `-from 2024-01-01 -to 2024-01-31` |
| `-category` | 카테고리 | `-category food` |
| `-type` | `income` / `expense` | `-type expense` |
| `-q` | 메모에 들어간 단어 (대소문자 무시) | `-q 친구` |
| `-tag` | 태그 | `-tag meal` |

조건을 여러 개 주면 모두 만족하는 거래만 보여줍니다.

### 7.4 update: 수정 (바꿀 항목만 옵션으로)

```
> python -m budget_app update -id TX-000003 -amount 35000 -tags "meal,friend,birthday"
[수정 완료] TX-000003 | 2024-02-03 | expense | food | 35,000원 | 친구랑 저녁 | #meal #friend #birthday
```

옵션: `-id`(필수), `-date`, `-type`, `-category`, `-amount`, `-memo`, `-tags`. 지정하지 않은 항목은 그대로 둡니다. id는 `tx-000003` 처럼 소문자로 써도 됩니다.

### 7.5 delete: 삭제

```
> python -m budget_app delete -id TX-000002
[삭제 완료] TX-000002 | 2024-01-05 | expense | rent | 150,000원 | 월세
```

### 7.6 category: 카테고리 관리

```
> python -m budget_app category list
- food (사용 1건)
- transport (사용 0건)
...
> python -m budget_app category add -name cafe
[저장 완료] category=cafe
> python -m budget_app category remove -name salary
[오류] 'salary' 카테고리를 사용하는 거래가 3건 있어서 삭제할 수 없습니다.
[힌트] update -id <id> -category <다른 카테고리> 로 바꾼 뒤 다시 삭제하세요.
```

- 이름은 앞뒤 공백을 지우고 소문자로 통일합니다. 글자 · 숫자 · `_` · `-` 로 1~20자 (한글 가능).
- `-name` 없이 실행하면 대화형으로 묻습니다.
- 사용 중인 카테고리와 마지막 남은 카테고리는 삭제할 수 없습니다.

### 7.7 budget: 월 예산

```
> python -m budget_app budget set -month 2024-01 -amount 120000
[저장 완료] 2024-01 예산 120,000원

> python -m budget_app budget show -month 2024-01
2024-01 예산: 120,000원

> python -m budget_app budget show -month 2024-05
[오류] 2024-05 예산이 없습니다.
[힌트] 예: budget set -month 2024-05 -amount 500000
```

같은 달에 다시 `set` 하면 새 금액으로 바뀝니다.

### 7.8 summary: 월별 요약

```
> python -m budget_app summary -month 2024-01
[2024-01 요약]
총 수입: 3,000,000원
총 지출: 150,000원
잔액: 2,850,000원
예산: 120,000원 (사용률 125.0%)
[경고] 예산을 30,000원 넘었습니다.

지출 TOP 3
1) rent 150,000원
```

| 옵션 | 뜻 | 기본값 |
|---|---|---|
| `-month` | 정리할 달 (필수) | — |
| `-top` | 지출 TOP 개수 (1 이상) | 3 |

거래가 없는 달은 `[안내] 2024-05 데이터 없음` 을 보여줍니다. 예산이 있으면 사용률을 보여주고, 넘으면 `[경고]` 를 보여줍니다.

### 7.9 import / export: CSV

```
> python -m budget_app import -from samples\import.csv
[건너뜀] 7번째 줄: '2024-03-40'은(는) 올바른 날짜가 아닙니다.
[건너뜀] 8번째 줄: 'snack' 카테고리는 없습니다.
[완료] imported=5, skipped=2

> python -m budget_app export -out march.csv -month 2024-03
[완료] march.csv (5 records)
```

- `import` 는 규칙에 맞는 줄만 등록하고, 잘못된 줄은 **몇 번째 줄인지와 이유**를 보여주고 건너뜁니다.
- `export` 는 `-month` 또는 `-from` / `-to` 중 하나가 **꼭 필요**합니다. 실수로 전체 데이터를 내보내지 않게 하기 위해서입니다. 파일 이름은 `.csv` 로 끝나야 합니다.

---

## 8. CSV 형식

| 항목 | 규칙 |
|---|---|
| 인코딩 | UTF-8 (가져올 때는 엑셀이 붙이는 BOM 이 있어도 읽음) |
| 첫 줄 | 제목 줄 `date,type,category,amount,memo,tags` |
| `date` | `YYYY-MM-DD` |
| `type` | `income` / `expense` |
| `category` | 등록된 카테고리 |
| `amount` | 1 이상의 정수 |
| `memo` | 선택 |
| `tags` | 선택. 여러 개면 쉼표로 구분하고 칸 전체를 큰따옴표로 감쌈 |

```csv
date,type,category,amount,memo,tags
2024-03-01,income,salary,3000000,월급,
2024-03-02,expense,food,12000,점심,"meal,friend"
```

`export` 로 만든 CSV를 다시 `import` 하면 같은 내용이 들어가는 것을 테스트로 확인했습니다.

---

## 9. 보너스: backup · recurring · 표 정렬

### 9.1 backup: 저장 파일 백업

```
> python -m budget_app backup
[백업 완료] data\backups\backup-20261231-211540.zip
```

저장 파일 4개를 시각이 들어간 zip 파일 하나로 묶어 `data\backups` 에 만듭니다. 같은 이름이 있으면 덮어쓰지 않습니다.

### 9.2 recurring: 매달 반복되는 거래

월세 · 월급처럼 매달 같은 거래를 규칙으로 등록해 두고, 한 달치를 한 번에 만듭니다.

```
> python -m budget_app recurring add
타입 (income/expense): expense
매달 며칠 (1~31): 31
등록된 카테고리: food, transport, rent, salary, etc
카테고리: rent
금액 (원): 150000
메모 (없으면 엔터): 월세
[저장 완료] id=RC-001

> python -m budget_app recurring list
RC-001 | 매달 31일 | expense | rent | 150,000원 | 월세
RC-002 | 매달 25일 | income | salary | 3,000,000원 | 월급

> python -m budget_app recurring apply -month 2024-04
[완료] 2024-04 created=2, skipped=0

> python -m budget_app recurring apply -month 2024-04
[건너뜀] RC-001: 2024-04 거래를 이미 만들었습니다.
[건너뜀] RC-002: 2024-04 거래를 이미 만들었습니다.
[완료] 2024-04 created=0, skipped=2
```

| 규칙 | 설명 |
|---|---|
| 중복 방지 | 규칙마다 거래를 만든 달을 `applied` 에 기록해서, 같은 달에 두 번 만들지 않음 |
| 월말 보정 | 31일 규칙인데 그 달에 31일이 없으면 마지막 날로 만듦 (4월 → 30일, 2024년 2월 → 29일) |
| 삭제 | `recurring remove -id RC-001`. 이미 만든 거래는 그대로 둠 |

### 9.3 표 정렬 출력

`list` 와 `search` 는 결과를 칸이 맞는 표로 보여줍니다. 한글은 화면에서 2칸을 차지해서 글자 수로 맞추면 칸이 어긋나기 때문에, `unicodedata.east_asian_width` 로 **화면 칸 수**를 세서 맞췄습니다. 금액은 오른쪽 정렬했습니다. 이 일은 `formatter.py` 에 따로 두었습니다.

---

## 10. 입력 검증과 오류 처리

### 10.1 검증 규칙

| 항목 | 규칙 | 예 (허용) | 예 (거부) |
|---|---|---|---|
| 날짜 | 실제 있는 날짜, `YYYY-MM-DD` | `2024-02-29` | `2024-13-01`, `2024-02-30` |
| 월 | `YYYY-MM` | `2024-01` | `2024-13` |
| 타입 | income / expense (대소문자 무시) | `Expense` | `spend` |
| 카테고리 | 등록된 이름 (대소문자 무시) | `FOOD` | `snack` (등록 안 됨) |
| 금액 | 1 이상의 정수 | `15000` | `0`, `-5`, `abc` |
| 날짜(반복) | 1 ~ 31 | `25` | `32` |
| 태그 | 쉼표로 구분, 소문자, 빈 태그 · 중복 제거 | `meal, Meal,` → `["meal"]` | |
| 기간 | 시작 날짜 ≤ 끝 날짜 | | `-from 2024-02-01 -to 2024-01-01` |

### 10.2 오류 메시지와 종료 코드

오류는 모두 `[오류] 원인` / `[힌트] 해결 방법` 으로 보여주고, 스택 트레이스는 보여주지 않습니다.

| 종료 코드 | 오류 종류 | 예 |
|---|---|---|
| 0 | 성공 | |
| 1 | 예상하지 못한 오류 (안전망) | |
| 2 | 입력 · 옵션 오류 (`ValidationError`, 잘못된 명령어) | 날짜 형식, `-limit 0`, `-limit abc`, 바꿀 항목 없는 update |
| 3 | 찾는 데이터 없음 (`NotFoundError`) | 없는 거래 id, 예산 없는 달, 없는 반복 내역 |
| 4 | 파일 저장 · 읽기 오류 (`StorageError`) | 망가진 JSONL 줄, 없는 CSV 파일, 쓸 수 없는 폴더 |
| 130 | 사용자가 입력을 취소함 (Ctrl+C) | add 도중 취소 |

```
> python -m budget_app update -id TX-999 -memo x
[오류] 'TX-999' 거래는 없는 데이터입니다.
[힌트] list 로 거래 id를 확인하세요. 예: TX-000001
> echo $LASTEXITCODE
3

> python -m budget_app list
[오류] transactions.jsonl 10번째 줄을 읽을 수 없습니다.
[힌트] 파일을 직접 고쳤다면 그 줄의 JSON 형식을 확인하세요.
> echo $LASTEXITCODE
4
```

### 10.3 안전하게 저장하기 (원자적 교체)

수정 · 삭제 · 가져오기 · 반복 내역 적용은 파일 내용을 바꿔야 합니다. 원래 파일을 직접 고치다가 중간에 문제가 생기면 파일이 반쯤 망가질 수 있어서, **임시 파일에 전부 쓴 뒤 `os.replace` 로 한 번에 바꿔치기** 했습니다. 실패하면 임시 파일만 지우고 원래 파일은 그대로 둡니다. 이 동작은 테스트(`test_rewrite_failure_keeps_original`)로 확인했습니다.

---

## 11. 사용한 Python 문법

| 문법 | 위치 | 쓴 이유 |
|---|---|---|
| **dataclass** | `models.py` 의 `Transaction`, `Budget`, `Category`, `MonthlySummary`, `RecurringRule` | 데이터 모양을 한눈에 보이게 정의하고, `__init__` 을 직접 쓰지 않기 위해 |
| **제너레이터** | `storage.read_jsonl`, `storage.read_csv`, `TransactionService.iter_matching`, `CsvService._valid_rows` | 파일 전체를 한 번에 메모리에 올리지 않고 한 줄씩 처리하기 위해 |
| **데코레이터** | `decorators.py` 의 `handle_errors`, `log_command`, `timed` | 오류 처리 · 로그 · 시간 측정을 명령 함수마다 반복해서 쓰지 않기 위해 |
| **타입 힌트** | 모든 함수 | 어떤 값을 받고 돌려주는지 코드로 드러내기 위해 |
| `Literal` | `TxType = Literal["income", "expense"]` | 거래 타입이 두 가지뿐임을 표시 |
| `heapq.nlargest` | `TransactionService.latest` | 최신 N개만 기억하면서 파일을 끝까지 읽기 위해 (전체 정렬 불필요) |
| `dataclasses.replace` | `TransactionService.update` | 원래 거래에서 바꿀 항목만 바꾼 새 거래 만들기 |
| `calendar.monthrange` | `RecurringService.apply` | 그 달의 마지막 날짜 구하기 (월말 보정) |
| 사용자 정의 예외 | `errors.py` | 오류 종류마다 다른 종료 코드와 힌트를 주기 위해 |

### 11.1 데코레이터 적용 예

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
> python -m budget_app -verbose list -limit 1
[로그] 시작: list {'data_dir': './data', 'verbose': True, 'command': 'list', 'limit': 1}
ID        | 날짜       | 타입    | 카테고리 |     금액 | 메모        | 태그
----------+------------+---------+----------+----------+-------------+------
TX-000001 | 2024-02-03 | expense | food     | 30,000원 | 친구랑 저녁 | #meal
[로그] 실행 시간: cmd_list 0.14ms
[로그] 종료: list (종료 코드 0)
```

---

## 12. 테스트

```powershell
python -m unittest discover tests -v
```

```
Ran 18 tests in 0.142s

OK
```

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

테스트는 임시 폴더를 써서 실제 `data` 폴더를 건드리지 않습니다.

---

## 13. 개발 과정

| 단계 | 한 일 | 커밋 |
|---|---|---|
| 0 | 프로젝트 폴더, `.gitignore` | `Chore: 프로젝트 초기 설정 (.gitignore)` |
| 1 | 명령어 뼈대와 명령별 `-help` | `Feat: CLI 골격과 명령별 -help 추가` |
| 2 | 데이터 모델 (dataclass + 타입 힌트) | `Feat: Transaction, Budget, Category 데이터 모델 정의` |
| 3 | JSONL 저장소 (제너레이터, 원자적 교체, 파일 자동 생성) | `Feat: JSONL 저장소 구현` |
| 4 | 데코레이터로 오류 처리 · 로그 · 시간 측정, 종료 코드 | `Feat: 데코레이터로 예외 처리·실행 로그·시간 측정 분리` |
| 5 | category add / list / remove | `Feat: category add/list/remove 구현` |
| 6 | add (대화형, 입력 검증, 다시 묻기) | `Feat: add 대화형 거래 추가 + 입력 검증 및 재입력` |
| 7 | list (최신순, `-limit`) | `Feat: list 최신순 조회 + -limit 개수 제한` |
| 8 | update / delete | `Feat: update/delete 구현` |
| 9 | search | `Feat: search 조건 검색` |
| 10 | budget / summary | `Feat: budget set/show + summary 월별 요약` |
| 11 | import / export CSV | `Feat: import/export CSV 구현` |
| 12 | 보너스: 표 정렬, backup, recurring | `Feat: 표 정렬 출력 + backup`, `Feat: recurring 반복 내역` |
| 13 | unittest 테스트 18개 | `Test: unittest 자동 테스트 18개 추가` |
| 14 | README | `Docs: README 작성` |

---

## 14. 트러블슈팅

과제의 핵심 개념(제너레이터, 데코레이터 · 오류 처리, 테스트)을 직접 확인하게 된 사건만 정리했습니다.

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
| **결과 ①** | 예상하지 못한 오류였지만 `handle_errors` 의 마지막 `except Exception` 안전망이 잡아서, 스택 트레이스 대신 `[오류]` / `[힌트]` 한 줄로 나옴. `return` 줄을 복구해 해결 |
| **문제 ②** | 코드를 붙여 넣다가 `"""` 설명 문장이 잘리자, 실행하자마자 `SyntaxError` 와 긴 스택 트레이스가 나옴 |
| **원인 ②** | 문법 오류는 파일을 **불러오는 순간** 생김. `handle_errors` 는 `main()` 이 **실행될 때** 감싸는 데코레이터라서, 그보다 먼저 생긴 오류는 잡을 수 없음 |
| **배운 점** | 데코레이터는 함수가 실행될 때만 동작한다. 실행 중 오류는 안전망으로 막을 수 있지만, 문법 오류는 실행 전에 직접 고쳐야 한다 |

### 트러블슈팅 3: `python -m unittest` 로 실행하면 테스트가 0개

| 단계 | 내용 |
|---|---|
| **문제** | 프로젝트 폴더에서 `python -m unittest` 를 실행하자 `Ran 0 tests` / `NO TESTS RAN` |
| **원인** | `tests` 폴더에 `__init__.py` 가 없어서, 기본 탐색이 `tests` 폴더 안까지 들어가지 않음 |
| **해결** | 탐색할 폴더를 직접 지정: `python -m unittest discover tests -v` → 18개 실행, 모두 통과 |
| **배운 점** | 테스트가 "실패"가 아니라 "0개"면 테스트를 찾지 못한 것이다. 실행 방법을 README와 테스트 파일 맨 위에 적어 두었다 |

---

## 15. 배운 점과 향후 개선

### 15.1 배운 점

#### 화면 뒤에서 일하는 코드

지난 포트폴리오 과제는 눈에 보이는 화면을 만드는 일이었다면, 이번에는 까만 터미널 창 하나가 전부였습니다. 처음에는 보여줄 것이 없어서 막막했는데, 만들다 보니 오히려 화면 뒤에서 데이터가 어떻게 저장되고 검사되는지가 더 잘 보였습니다.

#### 나누어 두니 보이는 것

모델, 저장소, 서비스, CLI로 파일을 나눈 것이 처음에는 번거로워 보였습니다. 그런데 기능이 늘어날수록 "이건 검사 문제니까 `services.py`", "이건 파일 문제니까 `storage.py`" 하고 고칠 곳이 바로 떠올랐습니다. 보너스로 backup과 recurring을 붙일 때도 기존 코드를 거의 건드리지 않고 덧붙일 수 있었습니다. 나누는 것은 지금의 편함보다 나중의 나를 위한 일이라는 걸 알게 됐습니다.

#### 실패도 설계하는 것

이번 과제에서 가장 많이 신경 쓴 것은 잘 될 때가 아니라 잘못될 때였습니다. 날짜를 틀리게 쓰거나, 없는 id를 찾거나, 파일이 망가졌을 때 사용자가 무엇을 해야 하는지 알려 주는 일입니다. `[오류]` 다음 줄에 `[힌트]` 한 줄을 붙이는 것만으로 프로그램이 훨씬 친절해진다는 걸 느꼈습니다.

#### 제너레이터가 멈추는 순간

망가진 줄을 맨 아래에 넣었는데 오류가 나지 않았을 때, 처음에는 코드가 틀린 줄 알았습니다. 알고 보니 제너레이터가 필요한 첫 줄만 읽고 멈춘 것이었습니다. 책으로만 보던 "필요한 만큼만 읽는다"를 직접 눈으로 확인한 순간이었습니다.

### 15.2 향후 개선

| 항목 | 현재 | 개선 방향 |
|---|---|---|
| 정렬 | 최신순 고정 | `-sort amount` 처럼 금액순 정렬 옵션 |
| 백업 복원 | 백업 파일 만들기만 가능 | `restore` 명령으로 백업 zip에서 되돌리기 |
| 통계 | 한 달 요약 | 여러 달 지출 추이 비교 |
| 저장 | JSONL 파일 | 데이터가 많아지면 SQLite(`sqlite3`, 표준 라이브러리)로 바꾸기. 저장소 계층만 교체하면 됨 |

---

## 🔒 보안

- `data/` 폴더(개인 용돈 기록, 백업 파일 포함)와 내보낸 CSV는 `.gitignore` 로 업로드하지 않습니다. (`samples/` 의 연습용 CSV만 예외)
- 스크린샷의 이메일 주소와 사용자 폴더 경로는 마스킹합니다.
- 비밀번호, 토큰 같은 민감한 정보는 다루지 않습니다.
