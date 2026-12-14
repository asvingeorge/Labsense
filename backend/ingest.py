"""Only administrator-selected educational material belongs in docs."""

import hashlib
import json
from pathlib import Path
from functools import lru_cache
from urllib.parse import urlparse
from pypdf import PdfReader

BASE = Path(__file__).resolve().parent
DOCS = BASE / "docs"
NAME = "medical_knowledge"
REVIEW = "Source referenced · no clinician review"


@lru_cache
def collection():
    import chromadb
    from chromadb.config import Settings

    db = chromadb.PersistentClient(
        path=str(BASE / "medical_db"), settings=Settings(anonymized_telemetry=False)
    )
    return db.get_or_create_collection(NAME)


def chunks(text):
    text = " ".join(text.split())
    for start in range(0, len(text), 700):
        yield text[start : start + 800]
        if start + 800 >= len(text):
            break


def documents():
    for line in (DOCS / "starter.txt").read_text(encoding="utf8").splitlines():
        if not line.strip():
            continue
        title, slug, topic, body = line.split("|")
        yield (
            body,
            dict(
                title=title,
                source="MedlinePlus",
                url=f"https://medlineplus.gov/lab-tests/{slug}/",
                topic=topic,
                section=topic,
                review=REVIEW,
            ),
        )
    for f in sorted(DOCS.iterdir()):
        if f.name == "starter.txt" or f.suffix.lower() not in (".txt", ".pdf"):
            continue
        meta = json.loads(f.with_suffix(".json").read_text(encoding="utf8"))
        if (
            not all(meta.get(k) for k in ("topic", "title", "source", "url"))
            or urlparse(meta["url"]).scheme != "https"
        ):
            raise ValueError(f"Check metadata for {f.name}")
        meta.setdefault("review", REVIEW)
        pages = (
            [p.extract_text() or "" for p in PdfReader(f).pages]
            if f.suffix.lower() == ".pdf"
            else [f.read_text(encoding="utf8")]
        )
        for i, page in enumerate(pages, 1):
            for piece in chunks(page):
                yield (
                    piece,
                    dict(
                        meta,
                        section=f"Page {i}"
                        if f.suffix.lower() == ".pdf"
                        else meta["topic"],
                    ),
                )


def build():
    c = collection()
    entries = {
        hashlib.sha256((m["topic"] + m["url"] + d).encode()).hexdigest(): (d, m)
        for d, m in documents()
    }
    if entries:
        c.upsert(
            ids=list(entries),
            documents=[m["topic"] + " — " + d for d, m in entries.values()],
            metadatas=[m for d, m in entries.values()],
        )
    old = set(c.get(include=[])["ids"]) - entries.keys()
    if old:
        c.delete(ids=list(old))
    print("Indexed educational passages", c.count())


def search(topic, query):
    c = collection()
    if not c.count():
        return []
    res = c.query(
        query_texts=[topic + " " + query],
        where={"topic": topic},
        n_results=min(4, c.count()),
    )
    return [
        (d.split(" — ", 1)[-1], m)
        for d, m in zip(res["documents"][0], res["metadatas"][0])
        if m["topic"] == topic and m.get("url", "").startswith("https://")
    ]


if __name__ == "__main__":
    build()
