import { useRef, useEffect, useState } from "react";
import {
  Sparkles,
  Trash2,
  Copy,
  Check,
  ArrowUp,
  Plus,
  FileText,
  ClipboardList,
  ChartNoAxesColumn,
  Stethoscope,
  Droplet,
  BookOpen,
  ArrowUpRight,
  Layers,
} from "lucide-react";
const suggestions = [
  [ClipboardList, "Summarise my report"],
  [ChartNoAxesColumn, "Which results are outside the reference range?"],
  [Droplet, "Explain my haemoglobin"],
  [BookOpen, "What does WBC mean?"],
  [Stethoscope, "What should I ask my doctor?"],
];
function Answer({ m }) {
  const [copy, setCopy] = useState("");
  async function save() {
    try {
      await navigator.clipboard.writeText(m.answer);
      setCopy("Copied");
    } catch {
      setCopy("Select text to copy");
    }
    setTimeout(() => setCopy(""), 2000);
  }
  if (m.user) return <div className="user">{m.answer}</div>;
  return (
    <article>
      <Sparkles />
      <div>
        <div className="answer">
          {m.answer.split("\n").map((line, i) => (
            <div key={i}>
              {[
                "What it measures",
                "Ask your doctor",
                "Report summary",
                "Questions for your doctor",
                "Outside the printed range",
              ].includes(line) ||
              (!i && line.includes("· page")) ? (
                <strong>{line}</strong>
              ) : (
                line || <br />
              )}
            </div>
          ))}
        </div>
        {!!m.sources.length && (
          <details>
            <summary>Sources ({m.sources.length})</summary>
            {m.sources.map((s, i) => (
              <p key={i}>
                <a href={s.url} target="_blank" rel="noreferrer">
                  [{i + 1}] {s.source} · {s.title}
                </a>
                <small>
                  {s.section} · {s.review}
                </small>
              </p>
            ))}
          </details>
        )}
        <div className="meta">
          {m.mode}
          <button onClick={save} aria-label="Copy response">
            {copy ? <Check /> : <Copy />}
            {copy}
          </button>
        </div>
      </div>
    </article>
  );
}
export default function ChatBox({
  messages,
  ask,
  clear,
  busy,
  health,
  file,
  gemini,
  pdfUrl,
  upload,
}) {
  const [text, setText] = useState("");
  const feed = useRef();
  const uploadInput = useRef();
  useEffect(() => {
    const el = feed.current;
    el.scrollTo({ top: el.scrollHeight, behavior: "smooth" });
  }, [messages, busy]);
  function send() {
    if (text.trim() && !busy) {
      ask(text);
      setText("");
    }
  }
  return (
    <section className="right">
      <div className="bar">
        <Sparkles />
        <h2>LabSense assistant</h2>
        <button
          className="icon"
          disabled={!!busy || !messages.length}
          onClick={clear}
          title="Clear chat"
        >
          <Trash2 />
        </button>
      </div>
      <div ref={feed} className="feed" aria-live="polite">
        {!messages.length ? (
          <div className="welcome">
            <div className="orb">
              <Sparkles />
            </div>
            <h1>{file ? "Your report is ready" : "How can I help?"}</h1>
            <p>
              {file
                ? "Choose a question below or select a test in your report to explore the result."
                : "Upload your laboratory report to get started, or ask a general question about medical terminology."}
            </p>
            <div className="suggestions">
              {suggestions.map(([Icon, q]) => (
                <button key={q} disabled={!!busy} onClick={() => ask(q)}>
                  <Icon />
                  {q}
                  <ArrowUpRight />
                </button>
              ))}
            </div>
          </div>
        ) : (
          messages.map((m, i) => <Answer m={m} key={i} />)
        )}
        {busy === "ask" && (
          <div className="typing">
            {gemini && health?.gemini
              ? "Analyzing the relevant report rows and sources…"
              : "Checking indexed sources…"}
          </div>
        )}
      </div>
      <div className="compose">
        {(file || pdfUrl) && (
          <div className="attachment-row">
            {pdfUrl ? (
              <button
                className="pdf-view"
                type="button"
                onClick={() => window.open(pdfUrl, "_blank", "noopener,noreferrer")}
              >
                <FileText /> View PDF
              </button>
            ) : (
              <span className="pdf-unavailable">PDF preview unavailable for saved history</span>
            )}
            <span className="attached-name" title={file}>{file}</span>
          </div>
        )}
        <div className="input">
          <input
            ref={uploadInput}
            hidden
            type="file"
            accept=".pdf,application/pdf"
            onChange={(event) => {
              const selected = event.target.files?.[0];
              if (selected) upload(selected);
              event.target.value = "";
            }}
          />
          <button
            className="attach"
            type="button"
            aria-label="Upload a PDF"
            title="Upload a PDF"
            disabled={!!busy}
            onClick={() => uploadInput.current?.click()}
          >
            <Plus />
          </button>
          <textarea
            rows="1"
            aria-label="Ask LabSense"
            placeholder="Ask about a result or lab term…"
            maxLength={800}
            value={text}
            onChange={(e) => setText(e.target.value)}
            onKeyDown={(e) => {
              if (
                e.key === "Enter" &&
                !e.shiftKey &&
                !e.nativeEvent.isComposing
              ) {
                e.preventDefault();
                send();
              }
            }}
          />
          <button
            className="primary"
            aria-label="Send question"
            disabled={!text.trim() || !!busy}
            onClick={send}
          >
            <ArrowUp />
          </button>
        </div>
        <div className="mode">
          {health?.gemini ? (
            <span>
              Gemini uses your question, extracted report results and matched
              sources to draft answers. The PDF and chat history are not sent.
            </span>
          ) : (
            <>
              <Layers />
              {health?.pieces
                ? "Local sources · add a Gemini key for AI answers"
                : "Start the backend and index sources for explanations"}
            </>
          )}
        </div>
      </div>
    </section>
  );
}
