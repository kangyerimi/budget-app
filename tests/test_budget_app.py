"""용돈 기입장 자동 테스트.

실행: python -m unittest discover tests -v
테스트마다 임시 폴더를 쓰기 때문에 실제 data 폴더의 기록은 바뀌지 않는다.
"""

import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from budget_app.cli import main
from budget_app.errors import ValidationError
from budget_app.formatter import display_width
from budget_app.services import parse_amount, parse_date, parse_tags
from budget_app.storage import TransactionRepository, rewrite_jsonl


class ParseTest(unittest.TestCase):
    """입력 검사 함수"""

    def test_date(self) -> None:
        """날짜: 실제로 있는 날짜만 통과한다"""
        self.assertEqual(parse_date(" 2024-02-29 "), "2024-02-29")
        for wrong in ("2024-02-30", "2024-13-40", "어제", ""):
            with self.assertRaises(ValidationError):
                parse_date(wrong)

    def test_amount(self) -> None:
        """금액: 1 이상인 숫자만 통과한다"""
        self.assertEqual(parse_amount("3,000,000"), 3000000)
        for wrong in ("0", "-5", "abc", ""):
            with self.assertRaises(ValidationError):
                parse_amount(wrong)

    def test_tags(self) -> None:
        """태그: 빈 태그와 중복은 뺀다"""
        self.assertEqual(parse_tags("meal, friend,,meal"), ["meal", "friend"])

    def test_display_width(self) -> None:
        """표 정렬: 한글은 2칸으로 센다"""
        self.assertEqual(display_width("월급abc"), 7)


class CommandTest(unittest.TestCase):
    """명령어 실행"""

    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.data_dir = self.folder / "data"

        no_log = patch("budget_app.cli.setup_logging")     # 테스트 중에는 로그 파일을 만들지 않는다
        no_log.start()
        self.addCleanup(no_log.stop)

    def run_app(self, *args: str, inputs: tuple[str, ...] = ()) -> tuple[int, str]:
        """명령을 실행하고 (종료 코드, 화면에 나온 글자)를 돌려준다."""
        output = io.StringIO()
        with patch("builtins.input", side_effect=[*inputs, EOFError]):
            with redirect_stdout(output), redirect_stderr(output):
                code = main(["-data-dir", str(self.data_dir), *args])
        return code, output.getvalue()

    def add(self, *answers: str) -> None:
        """add 질문에 차례대로 답해서 거래를 넣는다."""
        code, output = self.run_app("add", inputs=answers)
        self.assertEqual(code, 0, output)

    def add_samples(self) -> None:
        self.add("2024-01-25", "income", "salary", "3000000", "월급", "")
        self.add("2024-01-05", "expense", "rent", "150000", "월세", "")
        self.add("2024-02-03", "expense", "food", "30000", "친구랑 저녁", "meal, friend")

    def ids(self) -> list[str]:
        return [tx.id for tx in TransactionRepository(self.data_dir).iter_all()]

    def test_first_run(self) -> None:
        """처음 실행: 저장 파일과 기본 카테고리를 만든다"""
        code, output = self.run_app("category", "list")
        self.assertEqual(code, 0)
        self.assertIn("- food", output)
        for name in ("transactions", "categories", "budgets", "recurring"):
            self.assertTrue((self.data_dir / f"{name}.jsonl").exists())

    def test_add_retries(self) -> None:
        """add: 틀리면 다시 묻고, 맞는 값을 저장한다"""
        code, output = self.run_app("add", inputs=(
            "2024-02-30", "2024-02-03", "spend", "expense", "snack", "food", "-5", "30000", "", "",
        ))
        self.assertEqual(code, 0)
        self.assertEqual(output.count("[오류]"), 4)
        self.assertEqual(self.ids(), ["TX-000001"])

    def test_add_cancel(self) -> None:
        """add: 중간에 취소하면 저장하지 않는다"""
        code, _ = self.run_app("add", inputs=("2024-02-03",))
        self.assertEqual(code, 130)
        self.assertEqual(self.ids(), [])

    def test_list_order_and_limit(self) -> None:
        """list: 최신순으로 정한 개수만 보여준다"""
        self.add_samples()
        _, output = self.run_app("list", "-limit", "2")
        self.assertLess(output.index("TX-000003"), output.index("TX-000001"))
        self.assertNotIn("TX-000002", output)
        self.assertEqual(self.run_app("list", "-limit", "0")[0], 2)

    def test_search(self) -> None:
        """search: 모든 조건에 맞는 거래만 찾는다"""
        self.add_samples()
        _, output = self.run_app("search", "-type", "expense", "-from", "2024-02-01", "-tag", "meal", "-q", "저녁")
        self.assertIn("[검색 완료] 1건", output)
        self.assertIn("조건에 맞는 거래가 없습니다", self.run_app("search", "-q", "커피")[1])
        self.assertEqual(self.run_app("search", "-from", "2024-02-01", "-to", "2024-01-01")[0], 2)

    def test_update_and_delete(self) -> None:
        """update/delete: 고치고 지우며, 없는 id는 오류로 알린다"""
        self.add_samples()
        self.assertEqual(self.run_app("update", "-id", "TX-000002", "-memo", "1월 월세")[0], 0)
        changed = TransactionRepository(self.data_dir).get("TX-000002")
        self.assertEqual((changed.memo, changed.amount), ("1월 월세", 150000))
        self.assertEqual(self.run_app("delete", "-id", "TX-000002")[0], 0)
        self.assertEqual(self.ids(), ["TX-000001", "TX-000003"])
        self.assertEqual(self.run_app("delete", "-id", "TX-000002")[0], 3)
        self.assertEqual(self.run_app("update", "-id", "TX-000099", "-memo", "a")[0], 3)

    def test_summary_and_budget(self) -> None:
        """summary: 합계, 예산 사용률, 초과 경고, 데이터 없음"""
        self.add_samples()
        self.run_app("budget", "set", "-month", "2024-01", "-amount", "500000")
        self.run_app("budget", "set", "-month", "2024-02", "-amount", "20000")
        january = self.run_app("summary", "-month", "2024-01")[1]
        self.assertIn("잔액: 2,850,000원", january)
        self.assertIn("사용률 30.0%", january)
        self.assertNotIn("[경고]", january)
        self.assertIn("[경고]", self.run_app("summary", "-month", "2024-02")[1])
        self.assertIn("데이터 없음", self.run_app("summary", "-month", "2024-05")[1])

    def test_category_in_use(self) -> None:
        """category: 사용 중인 카테고리는 지울 수 없다"""
        self.add_samples()
        self.assertEqual(self.run_app("category", "remove", "-name", "food")[0], 2)
        self.assertEqual(self.run_app("category", "remove", "-name", "etc")[0], 0)

    def test_export_and_import(self) -> None:
        """export/import: 내보낸 파일을 그대로 다시 가져올 수 있다"""
        self.add_samples()
        path = self.folder / "export.csv"
        self.assertEqual(self.run_app("export", "-out", str(path))[0], 2)       # 기간이 없으면 오류
        self.assertIn("(1 records)", self.run_app("export", "-out", str(path), "-month", "2024-02")[1])
        self.assertIn("imported=1, skipped=0", self.run_app("import", "-from", str(path))[1])
        original, copied = (TransactionRepository(self.data_dir).get(i) for i in ("TX-000003", "TX-000004"))
        self.assertEqual((copied.date, copied.memo, copied.tags), (original.date, original.memo, original.tags))

    def test_import_skips_wrong_rows(self) -> None:
        """import: 잘못된 줄은 건너뛴다"""
        path = self.folder / "import.csv"
        path.write_text(
            "date,type,category,amount,memo,tags\n"
            "2024-03-01,income,salary,1000,,\n"
            "2024-03-40,expense,food,1000,,\n"
            "2024-03-02,expense,snack,1000,,\n",
            encoding="utf-8",
        )
        self.assertIn("imported=1, skipped=2", self.run_app("import", "-from", str(path))[1])

    def test_backup(self) -> None:
        """backup: 백업 파일을 만든다"""
        self.assertEqual(self.run_app("backup")[0], 0)
        self.assertEqual(len(list((self.data_dir / "backups").glob("backup-*.zip"))), 1)

    def test_recurring(self) -> None:
        """recurring: 월말 날짜를 맞추고, 같은 달은 한 번만 만든다"""
        self.run_app("recurring", "add", inputs=("expense", "31", "rent", "150000", "월세"))
        self.assertIn("created=1", self.run_app("recurring", "apply", "-month", "2024-02")[1])
        self.assertIn("created=0, skipped=1", self.run_app("recurring", "apply", "-month", "2024-02")[1])
        self.assertEqual([tx.date for tx in TransactionRepository(self.data_dir).iter_all()], ["2024-02-29"])

    def test_broken_file(self) -> None:
        """망가진 파일: 긴 오류 대신 원인과 힌트를 보여준다"""
        self.run_app("list")
        (self.data_dir / "transactions.jsonl").write_text("{망가진 줄\n", encoding="utf-8")
        code, output = self.run_app("list")
        self.assertEqual(code, 4)
        self.assertIn("1번째 줄", output)
        self.assertNotIn("Traceback", output)

    def test_month_text_in_memo_is_not_counted(self) -> None:
        """성능 개선: 메모에 달 글자가 있어도 다른 달 거래는 요약·내보내기에 섞이지 않는다"""
        self.add("2024-02-10", "expense", "food", "1000", "2024-03 여행 계획", "")
        self.add("2024-03-05", "expense", "food", "2000", "", "")
        output = self.run_app("summary", "-month", "2024-03")[1]
        self.assertIn("총 지출: 2,000원", output)
        out_path = self.folder / "march.csv"
        self.run_app("export", "-out", str(out_path), "-month", "2024-03")
        self.assertEqual(len(out_path.read_text(encoding="utf-8").splitlines()), 2)   # 제목 줄 + 1건

    def test_missing_id_keeps_file_untouched(self) -> None:
        """성능 개선: 없는 id를 고치거나 지우면 파일을 바꾸지 않고 임시 파일도 남기지 않는다"""
        self.add_samples()
        path = self.data_dir / "transactions.jsonl"
        before = path.read_bytes()
        self.assertEqual(self.run_app("update", "-id", "TX-000099", "-memo", "a")[0], 3)
        self.assertEqual(self.run_app("delete", "-id", "TX-000099")[0], 3)
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual(list(self.data_dir.glob("*.tmp")), [])

    def test_quote_in_memo_does_not_confuse_id(self) -> None:
        """성능 개선: 메모에 "id" 같은 글자가 있어도 id를 정확히 찾는다"""
        self.add("2024-01-01", "expense", "food", "1000", 'a "id": "TX-000002" b', "")
        self.add("2024-01-02", "expense", "food", "2000", "둘째", "")
        self.assertEqual(self.run_app("update", "-id", "TX-000002", "-memo", "고침")[0], 0)
        repo = TransactionRepository(self.data_dir)
        self.assertEqual(repo.get("TX-000001").memo, 'a "id": "TX-000002" b')
        self.assertEqual(repo.get("TX-000002").memo, "고침")
        self.assertEqual(repo.next_id(), "TX-000003")

    def test_damaged_line_is_never_ignored(self) -> None:
        """망가진 줄: 요약에서 조용히 빼지 않고 몇 번째 줄인지 알린다"""
        self.add_samples()
        path = self.data_dir / "transactions.jsonl"
        good = path.read_text(encoding="utf-8")
        for damaged in ('{"id": "TX-000004", "type": "expense", "date": "2024-0', '{"id": "TX-000004"}', "[1, 2]"):
            path.write_text(good + damaged + "\n", encoding="utf-8")
            for command in (("list",), ("summary", "-month", "2024-01")):
                code, output = self.run_app(*command)
                self.assertEqual(code, 4, output)
                self.assertIn("4번째 줄", output)

    def test_wrong_encoding(self) -> None:
        """글자 형식: UTF-8 이 아니면 원인을 알리고, 메모장의 BOM 은 읽을 수 있다"""
        self.add_samples()
        path = self.data_dir / "transactions.jsonl"
        text = path.read_text(encoding="utf-8")
        path.write_bytes(text.encode("cp949"))
        code, output = self.run_app("list")
        self.assertEqual(code, 4)
        self.assertIn("UTF-8", output)
        path.write_bytes(text.encode("utf-8-sig"))
        self.assertEqual(self.run_app("list")[0], 0)

    def test_export_failure_keeps_old_csv(self) -> None:
        """export: 도중에 실패하면 원래 있던 CSV 를 그대로 둔다"""
        self.add_samples()
        with (self.data_dir / "transactions.jsonl").open("a", encoding="utf-8") as file:
            file.write("{망가진 줄\n")
        path = self.folder / "export.csv"
        path.write_text("원래 내용\n", encoding="utf-8")
        self.assertEqual(self.run_app("export", "-out", str(path), "-month", "2024-01")[0], 4)
        self.assertEqual(path.read_text(encoding="utf-8"), "원래 내용\n")
        self.assertEqual(list(self.folder.glob("*.tmp")), [])

    def test_category_used_by_recurring(self) -> None:
        """category: 반복 내역이 쓰는 카테고리도 지울 수 없다"""
        self.run_app("recurring", "add", inputs=("expense", "31", "rent", "150000", "월세"))
        code, output = self.run_app("category", "remove", "-name", "rent")
        self.assertEqual(code, 2)
        self.assertIn("RC-001", output)

    def test_rewrite_failure_keeps_original(self) -> None:
        """저장 도중 문제가 생겨도 원래 파일은 그대로다"""
        path = self.folder / "test.jsonl"
        path.write_text("원래 내용\n", encoding="utf-8")

        def broken_records():
            yield {"id": 1}
            raise RuntimeError("저장 중 문제 발생")

        with self.assertRaises(RuntimeError):
            rewrite_jsonl(path, broken_records())
        self.assertEqual(path.read_text(encoding="utf-8"), "원래 내용\n")
        self.assertEqual([file.name for file in self.folder.iterdir()], ["test.jsonl"])


if __name__ == "__main__":
    unittest.main()
