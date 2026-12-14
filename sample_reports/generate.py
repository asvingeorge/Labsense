"""Optional. Run with reportlab installed to regenerate the fictional samples."""

from pathlib import Path
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.colors import HexColor

cbc = [
    "Haemoglobin|10.20|g/dL|13 - 17|L",
    "RBC|4.60|million/uL|4.5 - 5.9|N",
    "WBC|11,400|/uL|4,000 - 11,000|H",
    "Platelets|250,000|/uL|150,000 - 450,000|N",
    "Haematocrit|39|%|40 - 52|L",
    "MCV|88|fL|80 - 100|N",
    "MCH|29|pg|27 - 33|N",
    "MCHC|33|g/dL|32 - 36|N",
    "Neutrophils|64|%|40 - 75|N",
    "Lymphocytes|26|%|20 - 40|N",
]
lipid = [
    "Total cholesterol|212|mg/dL|< 200|H",
    "HDL|38|mg/dL|> 40|L",
    "LDL|98|mg/dL|< 100|N",
    "Triglycerides|124|mg/dL|< 150|N",
]
combined = (
    cbc[:4]
    + lipid
    + [
        "Fasting glucose|105|mg/dL|70 - 99|H",
        "HbA1c|5.4|%|4 - 5.6|N",
        "Creatinine|0.86|mg/dL|0.6 - 1.2|N",
        "ALT|22|U/L|7 - 56|N",
        "TSH|2.40|mIU/L|0.4 - 4.0|N",
        "Uric acid|4.2|mg/dL||",
    ]
)
for key, title, rows in [
    ("CBC", "Complete blood count", cbc),
    ("Lipids", "Lipid profile", lipid),
    ("Combined", "Combined laboratory report", combined),
]:
    c = Canvas(str(Path(__file__).with_name(key + ".pdf")), pagesize=(595, 842))
    c.setTitle("Labsense  /  " + title + "  /  Fictional")

    def label(x, y, s, size=11, bold=False, color="#193655"):
        c.setFillColor(HexColor(color))
        c.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        c.drawString(x, y, s)

    label(
        40, 783, "Labsense     /     FICTIONAL DEMONSTRATION DATA", 11, True, "#02786B"
    )
    label(40, 731, title, 25, True)
    label(40, 703, "Report date: 2026-05-18")
    for n, line in enumerate(["Test|Result|Unit|Reference|Flag"] + rows):
        y = 640 - 34 * n
        c.setFillColor(
            HexColor("#153957" if n == 0 else "#EEF7F8" if n % 2 else "#FFFFFF")
        )
        c.rect(38, y - 11, 519, 34, stroke=0, fill=1)
        for x, val in zip([48, 198, 284, 361, 513], line.split("|")):
            label(x, y, val, 10, n == 0, "#FFFFFF" if not n else "#183854")
    label(
        40,
        76,
        "Illustrative values and intervals only. No patient data. For software testing only.",
        10,
    )
    c.save()
