import unittest
from pathlib import Path
from io import BytesIO
from pypdf import PdfWriter
from fastapi.testclient import TestClient
import main
from extractor import extract, parse
from analyzer import REVIEW, MISSING
from agent import route


def sample(name):
    return (
        Path(__file__).resolve().parents[1] / "sample_reports" / (name + ".pdf")
    ).read_bytes()


class Analysis(unittest.TestCase):
    def test_samples(self):
        for name, n, high, low in [
            ("CBC", 10, 1, 2),
            ("Lipids", 4, 1, 1),
            ("Combined", 14, 3, 2),
        ]:
            r = extract(sample(name))
            self.assertEqual(
                (len(r.rows), r.counts()["high"], r.counts()["low"]), (n, high, low)
            )
            self.assertEqual(r.date, "2026-05-18")
        self.assertEqual(r.rows[0].value, "10.20")
        self.assertEqual(r.rows[2].value, "11,400")
        self.assertEqual(r.rows[-1].status, MISSING)

    def test_bounds(self):
        for value in ("12.00", "16", "14.001"):
            self.assertEqual(parse("Hb " + value + " g/dL 12 - 16", 1).status, "Within")
        self.assertEqual(parse("Hb 11.999 g/dL 12 - 16", 1).status, "Low")

    def test_single(self):
        for ref, status in [
            ("< 100", "High"),
            ("≥100", "Within"),
            (">100", "Low"),
            ("less than or equal to 100", "Within"),
            ("greater than 40", "Within"),
        ]:
            self.assertEqual(parse("LDL 100 mg/dL " + ref, 1).status, status)

    def test_ambiguous(self):
        for line in [
            "Hb 12 g/dL Male 13-17 Female 12-15",
            "WBC 4000 /uL 3000-5000 H",
            "Hb 10 g/dL 12-15 g/L",
            "Hb 12 mg/dL 10-14",
            "Hb <10 g/dL 12-14",
            "Hb 14 g/dL 12-16 11-13",
            "Hb 10 12-15",
        ]:
            self.assertEqual(parse(line, 1).status, REVIEW, line)

    def test_missing(self):
        self.assertEqual(parse("TSH 1.2 mIU/L", 1).status, MISSING)

    def test_alias(self):
        self.assertEqual(parse("SGPT 38 U/L 12 - 55", 2).test_name, "ALT")

    def test_unreadable(self):
        for encrypted in (True, False):
            doc = PdfWriter()
            doc.add_blank_page(width=400, height=400)
            if encrypted:
                doc.encrypt("example")
            raw = BytesIO()
            doc.write(raw)
            with self.assertRaises(ValueError):
                extract(raw.getvalue())

    def test_alerts(self):
        self.assertIn(
            "emergency", route("I have chest pain", main.Report(), [])["answer"]
        )
        self.assertIn(
            "clinician",
            route("prescribe medicine for LDL", main.Report(), [])["answer"],
        )

    def test_missing_result(self):
        self.assertIn(
            "could not find",
            route("Explain my TSH", extract(sample("CBC")), [])["answer"],
        )

    def test_outside(self):
        reply = route(
            "Which results are outside the reference range?", extract(sample("CBC")), []
        )
        self.assertIn("10.20", reply["answer"])
        self.assertNotIn("250,000", reply["answer"])


class API(unittest.TestCase):
    def setUp(self):
        main.sessions.clear()
        self.c = TestClient(main.app)

    def upload(self, key):
        res = self.c.post(
            "/upload", files={"file": ("report.pdf", sample(key), "application/pdf")}
        )
        self.assertEqual(res.status_code, 200)
        return res.json()["session_id"]

    def test_isolation(self):
        a, b = self.upload("Lipids"), self.upload("CBC")
        self.assertNotEqual(a, b)
        self.assertNotIn("LDL", self.c.get("/report/" + b).text)
        self.assertIn("LDL", self.c.get("/report/" + a).text)
        self.c.delete("/report/" + a)
        self.assertEqual(self.c.get("/report/" + a).status_code, 404)
        self.assertEqual(self.c.get("/report/" + b).status_code, 200)

    def test_timeout(self):
        a = self.upload("CBC")
        main.sessions[a]["time"] -= 1801
        self.assertEqual(self.c.get("/report/" + a).status_code, 404)

    def test_review(self):
        a = self.upload("Combined")
        path = "/report/" + a + "/13"
        data = {"value": "4.2", "unit": "mg/dL", "reference_text": "3-7"}
        self.assertEqual(self.c.patch(path, json=data).json()["counts"]["review"], 0)
        self.assertEqual(self.c.patch(path, json=data).status_code, 409)

    def test_clear(self):
        a = self.upload("CBC")
        self.c.post("/ask", json={"session_id": a, "question": "Explain my TSH"})
        self.assertTrue(main.sessions[a]["history"])
        self.c.post("/clear-chat", json={"session_id": a})
        self.assertEqual(main.sessions[a]["history"], [])

    def test_invalid(self):
        self.assertEqual(
            self.c.post("/upload", files={"file": ("a.pdf", b"not a PDF")}).status_code,
            422,
        )
        self.assertEqual(
            self.c.post(
                "/upload", files={"file": ("a.pdf", b"x" * 10485761)}
            ).status_code,
            413,
        )


if __name__ == "__main__":
    unittest.main()
