import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

from server.services.knowledge_manifest import main, validate_manifest


SAMPLE_PATH = Path(__file__).parent / "fixtures" / "knowledge_sources.sample.json"


class KnowledgeManifestTests(unittest.TestCase):
    def setUp(self):
        self.payload = json.loads(SAMPLE_PATH.read_text(encoding="utf-8"))

    def test_sample_file_is_valid(self):
        self.assertEqual(validate_manifest(self.payload), [])

    def test_missing_title_reports_source_and_field(self):
        self.payload[0].pop("title")

        errors = validate_manifest(self.payload)

        self.assertTrue(any("Nguồn 1" in error and "'title'" in error for error in errors))

    def test_required_text_field_cannot_be_whitespace_only(self):
        self.payload[0]["issuer"] = " \t "

        errors = validate_manifest(self.payload)

        self.assertTrue(any("Nguồn 1" in error and "'issuer'" in error for error in errors))

    def test_duplicate_id_is_rejected(self):
        duplicate = dict(self.payload[0], title="Tài liệu mẫu thứ hai")
        self.payload.append(duplicate)

        errors = validate_manifest(self.payload)

        self.assertTrue(any("Nguồn 2" in error and "'id'" in error and "trùng" in error for error in errors))

    def test_https_subdomain_is_accepted_and_lookalike_hostname_rejected(self):
        self.payload[0]["url"] = "https://daotao.ut.edu.vn/thong-bao/"
        self.assertEqual(validate_manifest(self.payload), [])

        self.payload[0]["url"] = "https://ut.edu.vn.example.com/"
        errors = validate_manifest(self.payload)

        self.assertTrue(any("'url'" in error and "hostname" in error for error in errors))

    def test_nonexistent_dates_are_rejected(self):
        for field in ("collected_on", "issued_on", "effective_on"):
            with self.subTest(field=field):
                source = dict(self.payload[0], **{field: "2026-02-30"})

                errors = validate_manifest([source])

                self.assertTrue(any(f"'{field}'" in error for error in errors))

    def test_non_padded_date_format_is_rejected(self):
        self.payload[0]["collected_on"] = "2028-2-9"

        errors = validate_manifest(self.payload)

        self.assertTrue(any("'collected_on'" in error for error in errors))

    def test_optional_dates_can_be_omitted(self):
        self.payload[0].pop("issued_on")
        self.payload[0].pop("effective_on")
        self.payload[0].pop("document_number")

        self.assertEqual(validate_manifest(self.payload), [])

    def test_cli_reports_malformed_json(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "broken.json"
            path.write_text("{", encoding="utf-8")
            output = io.StringIO()

            with redirect_stderr(output):
                result = main([str(path)])

        self.assertEqual(result, 1)
        self.assertIn("JSON không hợp lệ", output.getvalue())

    def test_cli_reports_missing_file(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "missing.json"
            output = io.StringIO()

            with redirect_stderr(output):
                result = main([str(path)])

        self.assertEqual(result, 1)
        self.assertIn("không tìm thấy file", output.getvalue())

    def test_cli_prints_source_count_for_valid_file(self):
        output = io.StringIO()

        with redirect_stdout(output):
            result = main([str(SAMPLE_PATH)])

        self.assertEqual(result, 0)
        self.assertIn("Hợp lệ: 1 nguồn.", output.getvalue())


if __name__ == "__main__":
    unittest.main()
