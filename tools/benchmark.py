"""대량 데이터 성능 측정 스크립트 (README '성능' 장의 근거)

실행: python tools/benchmark.py            (기본 100,000건)
      python tools/benchmark.py 10000      (건수 바꾸기)

임시 폴더에 가짜 거래를 만들어 측정하므로 실제 data 폴더는 바뀌지 않는다.
각 작업을 3번 실행해서 가운데 값(중앙값)을 보여준다.
"""

import json
import random
import statistics
import sys
import tempfile
import time
import tracemalloc
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from budget_app.services import (  # noqa: E402
    BudgetService, CsvService, SearchFilter, TransactionService,
)
from budget_app.storage import (  # noqa: E402
    DEFAULT_CATEGORIES, TRANSACTIONS_FILE, TransactionRepository, prepare_data_dir,
)

REPEAT = 3


def make_data(data_dir: Path, count: int) -> None:
    """가짜 거래 count 건을 JSONL 로 바로 쓴다 (2021~2024년, 날짜순)."""
    prepare_data_dir(data_dir)
    rng = random.Random(42)
    with (data_dir / TRANSACTIONS_FILE).open("w", encoding="utf-8") as file:
        for i in range(1, count + 1):
            day = i * 1461 // count                       # 4년(1461일)에 고르게 나눔
            year, rest = 2021 + day // 366, day % 366
            month, mday = min(rest // 31 + 1, 12), rest % 28 + 1
            tx_type = "income" if i % 20 == 0 else "expense"
            record = {
                "id": f"TX-{i:06d}", "type": tx_type, "date": f"{year}-{month:02d}-{mday:02d}",
                "amount": rng.randint(1, 500) * 100,
                "category": "salary" if tx_type == "income" else rng.choice(DEFAULT_CATEGORIES[:3]),
                "memo": rng.choice(["점심", "버스", "월세", "친구랑 저녁", "책"]),
                "tags": rng.sample(["meal", "friend", "work", "study"], k=rng.randint(0, 2)),
            }
            file.write(json.dumps(record, ensure_ascii=False) + "\n")


def measure(label: str, func, results: list) -> None:
    times = []
    for _ in range(REPEAT):
        start = time.perf_counter()
        func()
        times.append((time.perf_counter() - start) * 1000)
    ms = statistics.median(times)
    results.append((label, ms))
    print(f"{label:<34} {ms:10.1f} ms")


def main() -> None:
    count = int(sys.argv[1]) if len(sys.argv) > 1 else 100_000
    with tempfile.TemporaryDirectory() as tmp:
        data_dir = Path(tmp) / "data"
        make_data(data_dir, count)
        size_mb = (data_dir / TRANSACTIONS_FILE).stat().st_size / 1024 / 1024
        print(f"거래 {count:,}건, transactions.jsonl {size_mb:.1f} MB, 각 작업 {REPEAT}회 중앙값\n")

        txs = TransactionService.from_data_dir(data_dir)
        repo = TransactionRepository(data_dir)
        budgets = BudgetService.from_data_dir(data_dir)
        csv_service = CsvService.from_data_dir(data_dir)
        target = f"TX-{count // 2:06d}"
        results: list = []

        measure("list -limit 10", lambda: txs.latest(10), results)
        measure("search -q 친구 -tag friend", lambda: txs.search(SearchFilter(keyword="친구", tag="friend")), results)
        measure("summary -month 2023-06", lambda: budgets.summarize("2023-06", 3), results)
        measure("다음 id 만들기 (next_id)", repo.next_id, results)
        measure("add 1건 (next_id + 덧붙이기)",
                lambda: txs.add("2024-12-31", "expense", "food", 1000, "", []), results)
        measure("update 1건 (가운데 id)", lambda: txs.update(target, {"memo": "수정"}), results)

        def delete_one() -> None:
            tx = txs.add("2024-12-31", "expense", "food", 1000, "", [])
            txs.delete(tx.id)
        measure("delete 1건 (add 1건 포함)", delete_one, results)

        export_path = Path(tmp) / "out.csv"
        measure("export -month 2023-06", lambda: csv_service.export(export_path, SearchFilter(month="2023-06")), results)
        small_csv = Path(tmp) / "small.csv"
        small_csv.write_text("date,type,category,amount,memo,tags\n"
                             + "2024-12-31,expense,food,1000,가져오기,\n" * 10, encoding="utf-8")
        measure("import 10건", lambda: csv_service.import_from(small_csv), results)

        tracemalloc.start()
        txs.latest(10)
        _, peak_stream = tracemalloc.get_traced_memory()
        tracemalloc.reset_peak()
        all_rows = list(repo.iter_all())
        _, peak_list = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        del all_rows
        print(f"\n메모리 최고점: list -limit 10 (제너레이터) {peak_stream / 1024 / 1024:.1f} MB"
              f" / 전체를 목록으로 읽기 {peak_list / 1024 / 1024:.1f} MB")


if __name__ == "__main__":
    main()
