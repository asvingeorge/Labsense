import asyncio
import logging
import os
from contextlib import asynccontextmanager, suppress
from secrets import token_urlsafe
from time import monotonic
from threading import RLock

from fastapi import FastAPI, UploadFile, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, ConfigDict
import agent
import ingest
from analyzer import Report, Row, analyze
from extractor import extract

# Session tokens appear in report URLs. Suppress access records on these routes.
logging.getLogger("uvicorn.access").addFilter(
    lambda record: "/report/" not in record.getMessage()
)
TTL = 1800
sessions = {}
lock = RLock()


def expire():
    with lock:
        for key in list(sessions):
            if monotonic() - sessions[key]["time"] >= TTL:
                sessions.pop(key)


async def cleanup():
    while True:
        await asyncio.sleep(30)
        expire()


@asynccontextmanager
async def lifespan(app):
    task = asyncio.create_task(cleanup())
    yield
    task.cancel()
    with suppress(asyncio.CancelledError):
        await task


app = FastAPI(title="Labsense", lifespan=lifespan)
frontend_origin = os.getenv("FRONTEND_ORIGIN", "").rstrip("/")
allowed_origins = ["http://localhost:5173", "http://127.0.0.1:5173"]
if frontend_origin:
    allowed_origins.append(frontend_origin)
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_methods=["GET", "POST", "DELETE", "PATCH"],
    allow_headers=["Content-Type"],
)


@app.middleware("http")
async def no_cache(request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response


class Session(BaseModel):
    session_id: str = Field(min_length=32, max_length=80)


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=800)
    session_id: str | None = None
    use_gemini: bool = False


class Answer(Session):
    answer: str
    sources: list[dict]
    mode: str
    context: list[str] = Field(default_factory=list)


class Dashboard(Session):
    report: Report
    counts: dict[str, int]


class Correction(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    value: str = Field(min_length=1, max_length=32)
    unit: str = Field(min_length=1, max_length=32)
    reference_text: str = Field(min_length=1, max_length=100)


class Restore(BaseModel):
    report: Report
    context: list[str] = Field(default_factory=list, max_length=6)


def create(report, history=None):
    with lock:
        expire()
        if len(sessions) >= 200:
            raise HTTPException(503, "Session capacity reached.")
        key = token_urlsafe(32)
        sessions[key] = dict(report=report, history=list(history or [])[-6:], time=monotonic(), mutex=RLock())
        return key


def lookup(key):
    with lock:
        expire()
        if key not in sessions:
            raise HTTPException(404, "Session expired. Start a new session.")
        sessions[key]["time"] = monotonic()
        return sessions[key]


@app.get("/")
def health():
    try:
        count = ingest.collection().count()
    except Exception:
        count = 0
    return dict(status="running", pieces=count, gemini=bool(os.getenv("GEMINI_API_KEY")))


@app.get("/report/{session_id}", response_model=Dashboard)
def dashboard(session_id: str):
    report = lookup(session_id)["report"]
    return Dashboard(session_id=session_id, report=report, counts=report.counts())


@app.post("/restore", response_model=Dashboard)
def restore(body: Restore):
    return dashboard(create(body.report, body.context))


@app.post("/upload", response_model=Dashboard)
def upload(file: UploadFile):
    try:
        if not (file.filename or "").lower().endswith(".pdf"):
            raise HTTPException(400, "Please select a PDF.")
        data = file.file.read(10485761)
        if len(data) > 10485760:
            raise HTTPException(413, "PDF exceeds 10 MB.")
        try:
            report = extract(data)
        except ValueError as e:
            msg = str(e)
            raise HTTPException(
                422,
                msg
                if msg.startswith(
                    ("Choose ", "A page", "Encrypted PDF", "No supported")
                )
                else "Unable to read PDF.",
            )
        except Exception:
            raise HTTPException(
                422, "Unable to extract this PDF reliably. Try a text-based report."
            )
        return dashboard(create(report))
    finally:
        file.file.close()


@app.patch("/report/{session_id}/{index}", response_model=Dashboard)
def verify(session_id: str, index: int, fields: Correction):
    session = lookup(session_id)
    with session["mutex"]:
        rows = session["report"].rows
        if not 0 <= index < len(rows):
            raise HTTPException(404, "Unknown result.")
        old = rows[index]
        if not old.needs_review:
            raise HTTPException(409, "Only uncertain rows can be verified.")
        new = analyze(
            Row(
                **fields.model_dump(),
                test_name=old.test_name,
                source_page=old.source_page,
                original=old.original,
                flag=old.flag,
                verified=True,
            )
        )
        if new.needs_review:
            raise HTTPException(422, new.reason)
        rows[index] = new
        session["history"].clear()
        return dashboard(session_id)


@app.post("/ask", response_model=Answer)
def ask(q: Question):
    key = q.session_id if q.session_id is not None else create(Report())
    s = lookup(key)
    with s["mutex"]:
            result = agent.route(q.question, s["report"], s["history"], q.use_gemini)
        return Answer(
            session_id=key,
            context=s["history"].copy(),
            **result,
        )


@app.post("/clear-chat")
def clear(body: Session):
    s = lookup(body.session_id)
    with s["mutex"]:
        s["history"].clear()
    return {"cleared": True}


@app.delete("/report/{session_id}")
def remove(session_id: str):
    with lock:
        sessions.pop(session_id, None)
    return {"removed": True}
