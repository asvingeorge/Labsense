"""Compare only a confirmed result and its own printed reference interval."""

import re
from decimal import Decimal
from pydantic import BaseModel, Field

NAMES = {
    "Haemoglobin": "hemoglobin|hb|hgb",
    "RBC": "red blood cells?|red blood cell count|rbc count",
    "WBC": "white blood cells?|white blood cell count|wbc count|tlc|total leukocyte count",
    "Platelets": "platelet count|plt|platelet",
    "Haematocrit": "hematocrit|hct|pcv",
    "MCV": "mean corpuscular volume",
    "MCH": "mean corpuscular hemoglobin",
    "MCHC": "mean corpuscular hemoglobin concentration",
    "Neutrophils": "neutrophil",
    "Lymphocytes": "lymphocyte",
    "Fasting blood sugar": "fbs|fasting (?:blood |plasma )?glucose|fpg",
    "Random blood sugar": "rbs|random (?:blood |plasma )?glucose",
    "HbA1c": "a1c|hba1c|glycated haemoglobin|hemoglobin a1c",
    "Total cholesterol": "cholesterol total|cholesterol, total|tc",
    "HDL": "hdl[- ]c|hdl cholesterol",
    "LDL": "ldl[- ]c|ldl cholesterol",
    "Triglycerides": "triglyceride|tg",
    "Creatinine": "serum creatinine",
    "Urea": "blood urea(?! nitrogen)|serum urea",
    "Uric acid": "serum uric acid",
    "ALT": "sgpt",
    "AST": "sgot",
    "Bilirubin": "total bilirubin|bilirubin total",
    "TSH": "thyroid stimulating hormone",
    "T3": "triiodothyronine|total t3",
    "T4": "thyroxine|total t4",
}
NUMBER = r"(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?"
REVIEW = "Needs review"
MISSING = "Range unavailable"


class Row(BaseModel):
    test_name: str
    value: str
    unit: str
    reference_text: str
    source_page: int
    flag: str = ""
    status: str = REVIEW
    reference_min: str | None = None
    reference_max: str | None = None
    needs_review: bool = True
    reason: str = ""
    original: str = ""
    verified: bool = False


class Report(BaseModel):
    rows: list[Row] = Field(default_factory=list)
    date: str = ""
    warnings: list[str] = Field(default_factory=list)
    skipped: int = 0

    def counts(self):
        return dict(
            total=len(self.rows),
            review=sum(r.needs_review for r in self.rows),
            **{
                s.lower(): sum(r.status == s for r in self.rows)
                for s in ("Within", "High", "Low")
            },
        )


def allowed(name):
    if name in ("Neutrophils", "Lymphocytes", "Haematocrit"):
        return ["%"]
    if name == "HbA1c":
        return ["%", "mmol/mol"]
    if name in ("Haemoglobin", "MCHC"):
        return ["g/dl", "g/l"]
    if name in ("RBC", "WBC", "Platelets"):
        scale = (
            ["million/ul", "million/cumm", "10^6/ul", "10^12/l"]
            if name == "RBC"
            else ["10^3/ul", "10^9/l", "k/ul", "thou/ul"]
        )
        return scale + ["cells/ul", "/ul", "/cumm", "/mm3", "cells/cumm", "cells/mm3"]
    if name == "MCV":
        return ["fl"]
    if name == "MCH":
        return ["pg"]
    if name in ("ALT", "AST"):
        return ["u/l", "iu/l"]
    if name == "TSH":
        return ["uiu/ml", "miu/l"]
    if name in ("T3", "T4"):
        return ["ug/dl", "ng/dl", "nmol/l"]
    return ["mg/dl", "mmol/l", "umol/l", "mg/l"]


def norm(t):
    return (
        t.lower()
        .replace("μ", "u")
        .replace("µ", "u")
        .replace("³", "3")
        .replace(" ", "")
        .lstrip("x×")
    )


def number(v):
    return Decimal(v.replace(",", ""))


def analyze(r):
    def review(reason):
        r.reason = reason
        return r

    if norm(r.unit) not in allowed(r.test_name):
        return review("Missing or unsupported unit. Check the original row.")
    if not re.fullmatch(NUMBER, r.value):
        return review("Check the result format or comparison sign.")
    ref = r.reference_text.strip().lower().replace("≤", "<=").replace("≥", ">=")
    if ref in ("", "-", "n/a", "na"):
        r.status = MISSING
        return review("No printed interval available.")
    for words, op in [
        ("less than or equal to", "<="),
        ("greater than or equal to", ">="),
        ("less than", "<"),
        ("greater than", ">"),
    ]:
        ref = ref.replace(words, op)
    pair = re.fullmatch(rf"({NUMBER})\s*(?:-|–|—|to)\s*({NUMBER})\s*(.*)", ref)
    single = re.fullmatch(rf"([<>]=?)\s*({NUMBER})\s*(.*)", ref)
    if not (pair or single):
        return review("The applicable interval is unclear.")
    a, b, suffix = (pair or single).groups()
    if suffix and norm(suffix) != norm(r.unit):
        return review("Check for different units or multiple reference ranges.")
    v = number(r.value)
    if pair:
        if number(a) > number(b):
            return review("Reversed interval.")
        r.reference_min, r.reference_max = a, b
        status = "Low" if v < number(a) else "High" if v > number(b) else "Within"
    elif a.startswith("<"):
        r.reference_max = b
        status = "High" if v > number(b) or (v == number(b) and a == "<") else "Within"
    else:
        r.reference_min = b
        status = "Low" if v < number(b) or (v == number(b) and a == ">") else "Within"
    if (
        r.flag
        and r.flag.lower()
        not in {
            "Low": ["low", "l", "↓"],
            "High": ["high", "h", "↑"],
            "Within": ["n", "normal"],
        }[status]
    ):
        return review("Printed flag conflicts with the interval or needs attention.")
    r.status, r.needs_review = status, False
    return r
