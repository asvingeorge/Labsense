import re
from io import BytesIO
from collections import Counter
import pdfplumber
from pypdf import PdfReader
from analyzer import NAMES, NUMBER, Row, Report, analyze, REVIEW

FLAG = r"(?:high|low|normal|critical|HH|LL|H|L|N|↑|↓|\*)"
LABELS = {
    name: re.compile(rf"^(?:{aliases}|{name})(?=\s|:|\(|$)", re.I)
    for name, aliases in NAMES.items()
}
VALUE = rf"[<>≤≥]?=?\s*{NUMBER}"
DATE = r"(?:report(?:ed)?(?: on)?|date of report|collection)(?: date)?\s*[:\-]?\s*(\d{1,4}[./-]\w{1,9}[./-]\d{1,4})"
ALERT = r"\b(?:critical|urgent|panic|alert|immediate(?:ly)?|HH|LL)\b"


def parse(line, page):
    line = " ".join(line.split())
    matches = [
        (match.end(), name)
        for name, pattern in LABELS.items()
        if (match := pattern.match(line))
    ]
    if not matches:
        return
    end, name = max(matches)
    tail = line[end:].lstrip(" :")
    alias = re.match(r"\(([\w ]+)\)\s*", tail)
    if alias and LABELS[name].fullmatch(alias[1]):
        tail = tail[alias.end() :]
    match = re.match(rf"({VALUE})(?=\s|$)\s*(.*)", tail)
    if not match:
        if not re.search(r"\d", tail):
            return
        return Row(
            test_name=name,
            value="",
            unit="",
            reference_text="",
            original=line,
            source_page=page,
            reason="Unclear row layout.",
        )
    value, rest = match.groups()
    flags = []
    for _ in range(2):
        found = re.search(rf"^(?:{FLAG})(?=\s|$)|(?<=\s)(?:{FLAG})$", rest, re.I)
        if not found:
            break
        flags.append(found[0])
        rest = (rest[: found.start()] + rest[found.end() :]).strip()
    unit = ""
    if rest and not re.match(r"(?:\d(?!0\^)|[<>≤≥]|less |greater )", rest, re.I):
        token = re.match(
            r"((?:[x×]\s*)?(?:cells|million)?\s*/\w+|\S+)\s*(.*)", rest, re.I
        )
        unit, rest = token.groups()
    inner = re.match(rf"({FLAG})\s+(.*)", rest, re.I)
    if inner:
        flags.append(inner[1])
        rest = inner[2]
    return analyze(
        Row(
            test_name=name,
            value=value,
            unit=unit,
            reference_text=rest,
            flag=" ".join(flags),
            original=line,
            source_page=page,
        )
    )


def extract(data):
    if not data.startswith(b"%PDF-"):
        raise ValueError("Choose a valid PDF.")
    reader = PdfReader(BytesIO(data))
    if reader.is_encrypted:
        raise ValueError("Encrypted PDF. Export an unlocked text PDF.")
    if not 1 <= len(reader.pages) <= 25:
        raise ValueError("Choose a report with 1 to 25 pages.")
    out = Report()
    with pdfplumber.open(BytesIO(data)) as pdf:
        for i, p in enumerate(pdf.pages, 1):
            text = reader.pages[i - 1].extract_text() or ""
            if not text.strip():
                raise ValueError("A page has no readable text. Scans are unsupported.")
            if date := re.search(DATE, text, re.I):
                out.date = date[1]
            lines = (p.extract_text() or text).splitlines()
            out.warnings.extend(
                f"Page {i} · {s}" for s in lines if re.search(ALERT, s, re.I)
            )
            tables = p.find_tables()
            # Preserve cell order for ruled tables. Read the remaining lines separately.
            table_lines = []
            for table in tables:
                for cells in table.extract():
                    table_lines.append(" ".join(c or "" for c in cells))
            if tables:

                def outside(obj):
                    return not any(
                        t.bbox[0] <= obj["x0"] <= t.bbox[2]
                        and t.bbox[1] <= obj["top"] <= t.bbox[3]
                        for t in tables
                    )

                lines = (
                    table_lines + (p.filter(outside).extract_text() or "").splitlines()
                )
            previous = None
            for s in lines:
                row = parse(s, i)
                if row:
                    out.rows.append(row)
                elif previous and re.search(
                    r"\b(?:men|women|male|female|adult|children|years?|yrs?|age)\b|^\s*\d+\s*[-–]\s*\d+",
                    s,
                    re.I,
                ):
                    previous.status, previous.needs_review, previous.reason = (
                        REVIEW,
                        True,
                        "Possible additional reference interval.",
                    )
                    previous.original += " / " + s
                elif re.search(r"\d", s) and not re.search(DATE, s, re.I):
                    out.skipped += 1
                previous = row
    if not out.rows:
        raise ValueError(
            "No supported lab rows found. Check the PDF layout or try a sample."
        )
    counts = Counter(r.test_name for r in out.rows)
    for row in out.rows:
        if counts[row.test_name] > 1:
            row.status, row.needs_review, row.reason = (
                REVIEW,
                True,
                "Repeated test. Check dates and results.",
            )
    return out
