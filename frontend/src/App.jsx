import { useState, useEffect, useCallback, useRef } from "react";
import {
  Sun,
  Moon,
  Plus,
  ShieldCheck,
  X,
  FileText,
  MessagesSquare,
  History,
  LogOut,
  Trash2,
} from "lucide-react";
import UploadBox from "./components/UploadBox";
import ReportSummary from "./components/ReportSummary";
import ChatBox from "./components/ChatBox";
import AuthScreen from "./components/AuthScreen";
import { supabase } from "./supabase";
import "./App.css";

const API = import.meta.env.VITE_API_URL || "http://localhost:8000";
const EMPTY_REPORT = { rows: [], date: "", warnings: [], skipped: 0 };
async function request(path, method = "GET", data) {
  const form = data instanceof FormData;
  const res = await fetch(API + path, {
    method,
    headers: form ? {} : { "Content-Type": "application/json" },
    body: form ? data : JSON.stringify(data),
    signal: AbortSignal.timeout(120000),
  });
  const result = await res.json();
  if (!res.ok)
    throw Error(
      typeof result.detail === "string"
        ? result.detail
        : "Check your input and try again.",
    );
  return result;
}

export default function App() {
  const [user, setUser] = useState(null),
    [authReady, setAuthReady] = useState(false);
  const [history, setHistory] = useState([]),
    [conversationId, setConversationId] = useState(null),
    [showHistory, setShowHistory] = useState(false);
  const [dark, setDark] = useState(localStorage.theme === "dark");
  const [health, setHealth] = useState(null),
    [session, setSession] = useState(null);
  const [file, setFile] = useState(""),
    [messages, setMessages] = useState([]);
  const [pdfUrl, setPdfUrl] = useState("");
  const pdfUrlRef = useRef("");
  const [context, setContext] = useState([]);
  const [error, setError] = useState(""),
    [busy, setBusy] = useState(""),
    [tab, setTab] = useState("report");
  const gemini = true;
  const [reset, setReset] = useState(0);
  function clearPdfPreview() {
    if (pdfUrlRef.current) URL.revokeObjectURL(pdfUrlRef.current);
    pdfUrlRef.current = "";
    setPdfUrl("");
  }
  useEffect(
    () => () => {
      if (pdfUrlRef.current) URL.revokeObjectURL(pdfUrlRef.current);
    },
    [],
  );
  useEffect(() => {
    const check = () =>
      request("/")
        .then(setHealth)
        .catch(() => setHealth(null));
    check();
    const timer = setInterval(check, 20000);
    return () => clearInterval(timer);
  }, []);
  useEffect(() => {
    if (!supabase) {
      setAuthReady(true);
      return;
    }
    supabase.auth.getSession().then(({ data }) => {
      setUser(data.session?.user || null);
      setAuthReady(true);
    });
    const { data } = supabase.auth.onAuthStateChange((_event, session) => {
      setUser(session?.user || null);
      setAuthReady(true);
    });
    return () => data.subscription.unsubscribe();
  }, []);
  const loadHistory = useCallback(async () => {
    if (!supabase || !user) return;
    const { data, error: dbError } = await supabase
      .from("conversations")
      .select("id,title,file_name,report,messages,context,updated_at")
      .order("updated_at", { ascending: false });
    if (dbError) throw dbError;
    setHistory(data || []);
  }, [user]);
  useEffect(() => {
    if (!user) {
      setHistory([]);
      return;
    }
    loadHistory().catch((e) => setError("Could not load saved history: " + e.message));
  }, [user, loadHistory]);
  useEffect(() => {
    if (!user || !supabase || !(conversationId || file || messages.length || session?.report?.rows?.length)) return;
    const timer = setTimeout(async () => {
      const firstQuestion = messages.find((m) => m.user)?.answer;
      const title = file || firstQuestion || "New conversation";
      const { data, error: dbError } = await supabase
        .from("conversations")
        .upsert({
          ...(conversationId ? { id: conversationId } : {}),
          user_id: user.id,
          title: title.slice(0, 120),
          file_name: file,
          report: session?.report || EMPTY_REPORT,
          messages,
          context,
          updated_at: new Date().toISOString(),
        })
        .select("id")
        .single();
      if (dbError) {
        setError("Could not save this conversation: " + dbError.message);
        return;
      }
      if (!conversationId) setConversationId(data.id);
      loadHistory().catch(() => {});
    }, 700);
    return () => clearTimeout(timer);
  }, [user, conversationId, session, messages, context, file, loadHistory]);
  useEffect(() => {
    if (!user) {
      setConversationId(null);
      setSession(null);
      setFile("");
      clearPdfPreview();
      setMessages([]);
      setContext([]);
    }
  }, [user]);
  useEffect(() => {
    document.documentElement.dataset.theme = localStorage.theme = dark
      ? "dark"
      : "light";
  }, [dark]);
  useEffect(() => {
    if (!session) return;
    const timer = setTimeout(() => {
      setSession(null);
      setFile("");
      clearPdfPreview();
      setMessages([]);
      setContext([]);
      setConversationId(null);
      setReset((x) => x + 1);
      setError("Session timed out. Upload a report to start again.");
    }, 1800000);
    return () => clearTimeout(timer);
  }, [session, messages]);
  const id = session?.session_id;
  async function run(action, fn) {
    if (busy) return;
    setBusy(action);
    setError("");
    try {
      await fn();
    } catch (e) {
      setError(
        e.name === "TimeoutError" || e.message === "signal timed out"
          ? "The backend took too long to respond. On Render, its first request after idle may take about a minute; wait for it to wake, then retry."
          : e.message === "Failed to fetch"
          ? "Cannot reach LabSense. Check the backend URL and that the API is running."
          : e.message,
      );
    } finally {
      setBusy("");
    }
  }
  function start() {
    run("reset", async () => {
      if (id) await request("/report/" + id, "DELETE").catch(() => {});
      setFile("");
      setSession(null);
      setMessages([]);
      setContext([]);
      clearPdfPreview();
      setConversationId(null);
      setTab("report");
      setReset((x) => x + 1);
    });
  }
  function upload(input) {
    run("upload", async () => {
      if (typeof input === "string") {
        const res = await fetch("/" + input + ".pdf");
        input = new File([await res.blob()], input + ".pdf", {
          type: "application/pdf",
        });
      }
      if (!input?.name.toLowerCase().endsWith(".pdf") || input.size > 10485760)
        throw Error("Choose a PDF up to 10 MB.");
      const data = new FormData();
      data.append("file", input);
      const next = await request("/upload", "POST", data);
      if (id) await request("/report/" + id, "DELETE").catch(() => {});
      clearPdfPreview();
      const url = URL.createObjectURL(input);
      pdfUrlRef.current = url;
      setPdfUrl(url);
      setSession(next);
      setMessages([]);
      setContext([]);
      setFile(input.name);
      setConversationId(null);
      setReset((x) => x + 1);
    });
  }
  function verify(index, values) {
    run("verify", async () => {
      const next = await request(
        "/report/" + id + "/" + index,
        "PATCH",
        values,
      );
      setSession(next);
      setMessages([]);
      setContext([]);
      setReset((x) => x + 1);
    });
  }
  function ask(q) {
    if (!q.trim()) return;
    run("ask", async () => {
      setTab("chat");
      setMessages((prev) => [...prev, { user: true, answer: q }]);
      const a = await request("/ask", "POST", {
        session_id: id,
        question: q,
        use_gemini: true,
      });
      if (!id) setSession({ session_id: a.session_id });
      setContext(a.context || []);
      setMessages((prev) => [...prev, a]);
    });
  }
  function clear() {
    run("clear", async () => {
      if (id) await request("/clear-chat", "POST", { session_id: id });
      setMessages([]);
      setContext([]);
      setReset((x) => x + 1);
    });
  }
  async function openConversation(item) {
    await run("restore", async () => {
      const restored = await request("/restore", "POST", { report: item.report || EMPTY_REPORT, context: item.context || [] });
      setSession(restored);
      clearPdfPreview();
      setFile(item.file_name || "");
      setMessages(item.messages || []);
      setContext(item.context || []);
      setConversationId(item.id);
      setShowHistory(false);
      setTab(item.messages?.length ? "chat" : "report");
      setReset((x) => x + 1);
    });
  }
  async function deleteConversation(item, event) {
    event.stopPropagation();
    const { error: dbError } = await supabase.from("conversations").delete().eq("id", item.id);
    if (dbError) setError("Could not delete saved conversation: " + dbError.message);
    else {
      setHistory((items) => items.filter((entry) => entry.id !== item.id));
      if (conversationId === item.id) start();
    }
  }
  async function signOut() {
    if (conversationId || file || messages.length || session?.report?.rows?.length) {
      const { error: saveError } = await supabase.from("conversations").upsert({
        ...(conversationId ? { id: conversationId } : {}),
        user_id: user.id,
        title: (file || messages.find((m) => m.user)?.answer || "New conversation").slice(0, 120),
        file_name: file,
        report: session?.report || EMPTY_REPORT,
        messages,
        context,
        updated_at: new Date().toISOString(),
      });
      if (saveError) {
        setError("Could not save before signing out: " + saveError.message);
        return;
      }
    }
    await supabase.auth.signOut();
  }
  if (!authReady) return <div className="auth-loading">Opening LabSense…</div>;
  if (!supabase) return (
    <main className="auth-shell"><section className="auth-card">
      <div className="auth-mark"><img src="/mark.svg" alt="" /></div>
      <p className="auth-kicker">SUPABASE SETUP</p><h1>Connect your project</h1>
      <p className="auth-intro">Add <code>VITE_SUPABASE_URL</code> and <code>VITE_SUPABASE_ANON_KEY</code> to <code>frontend/.env.local</code>, then restart the web app.</p>
    </section></main>
  );
  if (!user) return <AuthScreen />;
  return (
    <>
      <header>
        <nav>
          <div className="brand">
            <img src="/mark.svg" alt="" />
            LabSense
          </div>
          <span className="tag">
            Understand your reports. Ask with confidence.
          </span>
          <span
            className={"connection " + (health ? "online" : "")}
            title={
              health
                ? health.pieces + " educational passages indexed"
                : "Check FastAPI"
            }
          >
            {health ? "Connected" : "Offline"}
          </span>
          <button className="history-toggle" onClick={() => setShowHistory(!showHistory)}><History /> History</button>
          <span className="account-email">{user.email}</span>
          <button className="icon" title="Sign out" disabled={!!busy} onClick={signOut}><LogOut /></button>
          <button
            className="icon"
            aria-label="Toggle theme"
            onClick={() => setDark(!dark)}
          >
            {dark ? <Sun /> : <Moon />}
          </button>
          <button className="primary" disabled={!!busy} onClick={start}>
            <Plus />
            New session
          </button>
        </nav>
      </header>
      {showHistory && <aside className="history-drawer">
        <div className="history-heading"><h2>Saved conversations</h2><button className="icon" onClick={() => setShowHistory(false)} aria-label="Close history"><X /></button></div>
        <button className="history-new" onClick={() => { start(); setShowHistory(false); }}><Plus /> New conversation</button>
        {history.length ? history.map((item) => <div className={"history-item " + (item.id === conversationId ? "selected" : "")} key={item.id}>
          <button className="history-open" onClick={() => openConversation(item)}>
            <strong>{item.title}</strong><small>{new Date(item.updated_at).toLocaleString()}</small>
          </button>
          <button className="icon history-delete" title="Delete conversation" onClick={(e) => deleteConversation(item, e)}><Trash2 /></button>
        </div>) : <p className="history-empty">Your saved conversations will appear here.</p>}
      </aside>}
      <main>
        <div className="tabs">
          <button
            className={tab === "report" ? "active" : ""}
            onClick={() => setTab("report")}
          >
            <FileText />
            Report
          </button>
          <button
            className={tab === "chat" ? "active" : ""}
            onClick={() => setTab("chat")}
          >
            <MessagesSquare />
            Assistant
          </button>
        </div>
        {error && (
          <div role="alert">
            {error}
            <button
              className="icon"
              aria-label="Dismiss"
              onClick={() => setError("")}
            >
              <X />
            </button>
          </div>
        )}
        <div className={"panels " + tab}>
          <section className="left">
            <div className="bar">
              <FileText />
              <h2>Lab report</h2>
              {file && <small className="success">Uploaded</small>}
            </div>
            <UploadBox {...{ file, upload, busy, start }} />
            {file && (
              <ReportSummary key={reset} {...{ session, verify, ask, busy }} />
            )}
          </section>
          <ChatBox
            key={reset}
            {...{ messages, ask, clear, busy, gemini, health, file, pdfUrl, upload }}
          />
        </div>
        <footer>
          <ShieldCheck />
          LabSense provides educational explanations of laboratory reports. It
          does not replace professional medical advice, diagnosis or treatment.
        </footer>
      </main>
    </>
  );
}
