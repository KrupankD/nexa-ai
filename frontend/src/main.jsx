import React, { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import Markdown from "react-markdown";
import remarkGfm from "remark-gfm";
import highlight from "rehype-highlight";
import "highlight.js/styles/github-dark.css";
import {
  Menu,
  Plus,
  Send,
  Paperclip,
  Square,
  Download,
  Copy,
  ThumbsUp,
  ThumbsDown,
  RotateCw,
  ChartColumn,
  Search,
  MessageSquare,
  Sun,
  Moon,
  Trash2,
  Pencil,
  UserRound,
  X,
  FileText,
  Code2,
  BookOpen,
  PenLine,
  ArrowUpRight,
} from "lucide-react";
import { request, post, readEvents, session } from "./api";
import { Bars, Dashboard } from "./Charts";
import "./style.css";

const examples = [
  [
    Code2,
    "Explain some code",
    "Explain binary search with a Python example.",
    "Coding Assistant",
  ],
  [
    BookOpen,
    "Study a concept",
    "Teach me bagging and boosting with a worked example.",
    "Study Assistant",
  ],
  [
    PenLine,
    "Draft something",
    "Draft a GitHub description for my data science portfolio.",
    "Content Writing Assistant",
  ],
];
const Icon = ({ label, children, ...props }) => (
  <button
    type="button"
    className="icon"
    title={label}
    aria-label={label}
    {...props}
  >
    {children}
  </button>
);
function App() {
  const [auth, setAuth] = useState(session),
    [form, setForm] = useState(""),
    [error, err] = useState(""),
    [busy, setBusy] = useState(false);
  const [config, cfg] = useState({ models: [], modes: [] }),
    [mode, setMode] = useState("General AI Assistant"),
    [model, setModel] = useState("");
  const [list, setList] = useState([]),
    [chat, setChat] = useState(null),
    [q, search] = useState(""),
    [draft, write] = useState("");
  const [partial, preview] = useState(null),
    [dashboard, stats] = useState(null),
    [open, sidebar] = useState(innerWidth > 760),
    [profile, profileMenu] = useState(false);
  const [light, theme] = useState(localStorage.nexaTheme === "light");
  const abort = useRef(null),
    file = useRef(null),
    bottom = useRef(null),
    revision = useRef(0);
  const act =
    (fn) =>
    async (...args) => {
      err("");
      try {
        await fn(...args);
      } catch (e) {
        if (e.name !== "AbortError") err(e.message);
      }
    };
  useEffect(() => {
    if (!form) return;
    function escape(e) {
      if (e.key === "Escape" && !busy) setForm("");
    }
    document.addEventListener("keydown", escape);
    return () => document.removeEventListener("keydown", escape);
  }, [form, busy]);
  function save(data) {
    sessionStorage.setItem("nexa-session", JSON.stringify(data));
    setAuth(data);
    setForm("");
    err("");
  }
  function logout() {
    sessionStorage.removeItem("nexa-session");
    setAuth(null);
    setList([]);
    setChat(null);
    stats(null);
    profileMenu(false);
    write("");
    search("");
    err("");
  }
  async function authenticate(kind, values) {
    setBusy(true);
    try {
      save(await post("/auth/" + kind, values));
    } finally {
      setBusy(false);
    }
  }
  useEffect(() => {
    const landing = document.getElementById("landing");
    landing.hidden = Boolean(auth);
    function enter(e) {
      const kind = e.target.closest("[data-open]")?.dataset.open;
      if (kind === "guest") act(() => authenticate("guest"))();
      else if (kind) setForm(kind);
    }
    landing.addEventListener("click", enter);
    return () => landing.removeEventListener("click", enter);
  }, [auth]);
  async function refresh() {
    const n = ++revision.current;
    const result = await request("/chats?q=" + encodeURIComponent(q));
    if (n === revision.current) setList(result);
  }
  useEffect(() => {
    if (auth)
      act(async () => {
        const data = await request("/config");
        cfg(data);
        setModel(data.models[0]);
      })();
  }, [auth]);
  useEffect(() => {
    if (auth) {
      const t = setTimeout(act(refresh), 120);
      return () => {
        clearTimeout(t);
        revision.current++;
      };
    }
  }, [auth, q]);
  useEffect(() => {
    bottom.current?.scrollIntoView({ block: "end" });
  }, [partial, chat?.messages?.length]);
  async function openChat(id) {
    const c = await request("/chats/" + id);
    setChat(c);
    setMode(c.mode);
    stats(null);
    write("");
    if (innerWidth <= 760) sidebar(false);
  }
  function fresh() {
    setChat(null);
    stats(null);
    write("");
    preview(null);
    if (innerWidth <= 760) sidebar(false);
  }
  async function ensure() {
    if (chat) return chat;
    const c = await post("/chats", { mode });
    setChat({ ...c, messages: [], documents: [] });
    await refresh();
    return c;
  }
  async function send(regenerate = false) {
    const content = draft.trim();
    if (busy || !model || (!regenerate && !content)) return;
    setBusy(true);
    const control = new AbortController();
    abort.current = control;
    try {
      const c = await ensure();
      preview({ question: regenerate ? "" : content, text: "", regenerate });
      const res = await request("/chats/" + c.id + "/stream", {
        method: "POST",
        body: JSON.stringify({ model, content, regenerate }),
        signal: control.signal,
        stream: true,
      });
      await readEvents(res, (e) => {
        if (e.delta) preview((p) => ({ ...p, text: p.text + e.delta }));
      });
      setChat(await request("/chats/" + c.id));
      write("");
      await refresh();
    } finally {
      preview(null);
      setBusy(false);
      abort.current = null;
    }
  }
  async function upload(f) {
    if (!f) return;
    if (f.size > 4 * 1024 ** 2) throw Error("Choose a file under 4 MiB.");
    setBusy(true);
    try {
      const c = await ensure(),
        data = new FormData();
      data.append("file", f);
      await request("/chats/" + c.id + "/documents", {
        method: "POST",
        body: data,
      });
      setChat(await request("/chats/" + c.id));
    } finally {
      setBusy(false);
      file.current.value = "";
    }
  }
  async function modify(kind) {
    if (kind === "rename") {
      const title = prompt("Conversation title", chat.title)?.trim();
      if (!title) return;
      await request("/chats/" + chat.id, {
        method: "PATCH",
        body: JSON.stringify({ title }),
      });
      setChat({ ...chat, title });
    } else {
      if (!confirm("Delete this conversation and its documents?")) return;
      await request("/chats/" + chat.id, { method: "DELETE" });
      fresh();
    }
    await refresh();
  }
  function download() {
    const a = document.createElement("a");
    const url = URL.createObjectURL(
      new Blob([JSON.stringify(chat, null, 2)], { type: "application/json" }),
    );
    a.href = url;
    a.download = "nexa-conversation-" + chat.id + ".json";
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  async function vote(id, rating) {
    await request("/messages/" + id + "/feedback", {
      method: "PUT",
      body: JSON.stringify({ rating }),
    });
    setChat(await request("/chats/" + chat.id));
  }
  const notice = error && (
    <div className="notice" role="alert">
      {error}
      <Icon label="Dismiss" onClick={() => err("")}>
        <X />
      </Icon>
    </div>
  );
  if (!auth)
    return (
      <>
        {notice}
        {(form || busy) && (
          <div className="veil">
            <div
              className="dialog"
              role="dialog"
              aria-modal="true"
              aria-label="Account access"
            >
              <span className="brandmark">✳</span>
              {busy && !form ? (
                <h2>Opening workspace…</h2>
              ) : (
                <form
                  onSubmit={act(async (e) => {
                    e.preventDefault();
                    await authenticate(
                      form,
                      Object.fromEntries(new FormData(e.target)),
                    );
                  })}
                >
                  <h2>
                    {form === "login" ? "Welcome back" : "Create your account"}
                  </h2>
                  <label>
                    Email
                    <input
                      autoFocus
                      required
                      type="email"
                      name="email"
                      autoComplete="email"
                    />
                  </label>
                  <label>
                    Password
                    <input
                      required
                      minLength={10}
                      maxLength={128}
                      type="password"
                      name="password"
                      autoComplete={
                        form === "login" ? "current-password" : "new-password"
                      }
                    />
                  </label>
                  <small>Use at least 10 characters.</small>
                  <button disabled={busy} className="primary">
                    {busy
                      ? "Please wait…"
                      : form === "login"
                        ? "Sign in"
                        : "Create account"}
                  </button>
                  <button type="button" onClick={() => setForm("")}>
                    Cancel
                  </button>
                </form>
              )}
            </div>
          </div>
        )}
      </>
    );
  const visible = chat?.messages || [];
  return (
    <div className={"app " + (light ? "light" : "")}>
      {notice}
      {open && (
        <aside>
          <a className="wordmark">
            <span className="brandmark">✳</span> Nexa AI
          </a>
          <button className="new" disabled={busy} onClick={fresh}>
            <Plus /> New chat
          </button>
          <label className="search">
            <Search />
            <input
              aria-label="Search conversation history"
              placeholder="Search history"
              value={q}
              onChange={(e) => search(e.target.value)}
            />
          </label>
          <p className="eyebrow">CONVERSATIONS</p>
          <div className="history">
            {list.map((c) => (
              <button
                className={chat?.id === c.id ? "selected" : ""}
                key={c.id}
                disabled={busy}
                onClick={act(() => openChat(c.id))}
              >
                <MessageSquare />
                {c.title}
              </button>
            ))}
            {!list.length && (
              <small>
                {q
                  ? "No matching conversations"
                  : "Your conversations appear here."}
              </small>
            )}
          </div>
          <button
            disabled={busy}
            onClick={act(async () => {
              stats(await request("/analytics"));
              if (innerWidth <= 760) sidebar(false);
            })}
          >
            <ChartColumn /> Analytics
          </button>
          <button onClick={() => profileMenu(!profile)} aria-expanded={profile}>
            <UserRound />
            {auth.guest ? "Guest workspace" : "My account"}
          </button>
          {profile && (
            <button disabled={busy} onClick={logout}>
              Sign out
            </button>
          )}
        </aside>
      )}
      <main className="workspace">
        <header>
          <Icon label="Toggle sidebar" onClick={() => sidebar(!open)}>
            <Menu />
          </Icon>
          <strong>
            {dashboard ? "Analytics" : chat?.title || "New conversation"}
          </strong>
          <div className="spacer" />
          <select
            aria-label="Language model"
            value={model}
            onChange={(e) => setModel(e.target.value)}
          >
            {config.models.map((x) => (
              <option key={x}>{x}</option>
            ))}
          </select>
          <Icon
            label="Toggle color theme"
            onClick={() => {
              theme(!light);
              localStorage.nexaTheme = light ? "dark" : "light";
            }}
          >
            {light ? <Moon /> : <Sun />}
          </Icon>
        </header>
        {dashboard ? (
          <div className="scroll">
            <Dashboard data={dashboard} />
          </div>
        ) : (
          <>
            <div className="scroll">
              <div className="column">
                {!visible.length && !partial && (
                  <section className="welcome">
                    <span className="brandmark large">✳</span>
                    <h1>Where shall we start?</h1>
                    <p>Ask a question, explore an idea, or bring a document.</p>
                    <div className="suggest">
                      {examples.map(([Glyph, label, text, m]) => (
                        <button
                          key={label}
                          onClick={() => {
                            write(text);
                            if (!chat) setMode(m);
                          }}
                        >
                          <Glyph />
                          <strong>{label}</strong>
                          <ArrowUpRight />
                        </button>
                      ))}
                    </div>
                  </section>
                )}
                {chat && (
                  <div className="tools">
                    <Icon
                      label="Rename chat"
                      disabled={busy}
                      onClick={act(() => modify("rename"))}
                    >
                      <Pencil />
                    </Icon>
                    <Icon label="Download chat" onClick={download}>
                      <Download />
                    </Icon>
                    <Icon
                      label="Delete chat"
                      disabled={busy}
                      onClick={act(() => modify("delete"))}
                    >
                      <Trash2 />
                    </Icon>
                  </div>
                )}
                {visible
                  .filter(
                    (m, i) =>
                      !(partial?.regenerate && i === visible.length - 1),
                  )
                  .map((m) => (
                    <article className={"message " + m.role} key={m.id}>
                      <small>{m.role === "user" ? "You" : "✳  Nexa AI"}</small>
                      <Markdown
                        remarkPlugins={[remarkGfm]}
                        rehypePlugins={[highlight]}
                        components={{ img: ({ alt }) => <span>{alt}</span> }}
                      >
                        {m.content}
                      </Markdown>
                      {m.sources.length > 0 && (
                        <details>
                          <summary>
                            Source passages ({m.sources.length})
                          </summary>
                          {m.sources.map((s, i) => (
                            <blockquote key={i}>
                              [{i + 1}] {s.name} {s.page && "· p. " + s.page}
                              <p>{s.text}</p>
                            </blockquote>
                          ))}
                        </details>
                      )}
                      {m.role === "assistant" && (
                        <div className="tools">
                          <Icon
                            label="Copy response"
                            onClick={act(() =>
                              navigator.clipboard.writeText(m.content),
                            )}
                          >
                            <Copy />
                          </Icon>
                          {[
                            [1, ThumbsUp],
                            [-1, ThumbsDown],
                          ].map(([v, G]) => (
                            <Icon
                              key={v}
                              label={v === 1 ? "Helpful" : "Unhelpful"}
                              aria-pressed={m.rating === v}
                              onClick={act(() => vote(m.id, v))}
                            >
                              <G />
                            </Icon>
                          ))}
                          {m === visible.at(-1) && (
                            <Icon
                              label="Regenerate response"
                              disabled={busy}
                              onClick={act(() => send(true))}
                            >
                              <RotateCw />
                            </Icon>
                          )}
                        </div>
                      )}
                    </article>
                  ))}
                {partial && (
                  <>
                    {partial.question && (
                      <article className="message user">
                        {partial.question}
                      </article>
                    )}
                    <article className="message assistant">
                      <small>✳ Nexa AI</small>
                      {partial.text ? (
                        <Markdown
                          components={{ img: ({ alt }) => <span>{alt}</span> }}
                        >
                          {partial.text}
                        </Markdown>
                      ) : (
                        <span className="typing">Thinking…</span>
                      )}
                    </article>
                  </>
                )}
                {chat?.documents.map((d) => (
                  <details className="attachment" key={d.id}>
                    <summary>
                      <FileText size={14} /> {d.name}
                    </summary>
                    {d.stats ? (
                      <>
                        <p>
                          {d.stats.rows} rows · {d.stats.columns.length} columns
                        </p>
                        <Bars
                          title="Column means"
                          data={Object.entries(d.stats.numeric).map(
                            ([label, v]) => ({ label, n: v.mean }),
                          )}
                        />
                        <pre>{JSON.stringify(d.stats.numeric, null, 2)}</pre>
                      </>
                    ) : (
                      <p>Indexed for questions in this conversation.</p>
                    )}
                  </details>
                ))}
                <div ref={bottom} />
              </div>
            </div>
            <footer>
              <div className="composer">
                <textarea
                  aria-label="Message Nexa AI"
                  placeholder="Message Nexa AI…"
                  value={draft}
                  maxLength={12000}
                  onChange={(e) => write(e.target.value)}
                  onKeyDown={(e) => {
                    if (
                      e.key === "Enter" &&
                      !e.shiftKey &&
                      !e.nativeEvent.isComposing
                    ) {
                      e.preventDefault();
                      act(() => send())();
                    }
                  }}
                />
                <div className="compose-tools">
                  <Icon
                    label="Attach document"
                    disabled={busy}
                    onClick={() =>
                      auth.guest
                        ? err(
                            "Sign in with a registered account to attach files.",
                          )
                        : file.current.click()
                    }
                  >
                    <Paperclip />
                  </Icon>
                  <input
                    hidden
                    type="file"
                    ref={file}
                    accept=".pdf,.docx,.txt,.csv"
                    onChange={act((e) => upload(e.target.files[0]))}
                  />
                  <select
                    aria-label="Assistant mode"
                    disabled={Boolean(chat) || busy}
                    value={mode}
                    onChange={(e) => setMode(e.target.value)}
                  >
                    {config.modes.map((x) => (
                      <option key={x}>{x}</option>
                    ))}
                  </select>
                  <div className="spacer" />
                  {busy ? (
                    <Icon
                      label="Stop generation"
                      disabled={!abort.current}
                      onClick={() => abort.current?.abort()}
                    >
                      <Square />
                    </Icon>
                  ) : (
                    <Icon
                      label="Send message"
                      className="send"
                      disabled={!draft.trim() || !model}
                      onClick={act(() => send())}
                    >
                      <Send />
                    </Icon>
                  )}
                </div>
              </div>
              <small>
                {busy
                  ? "Working…"
                  : "Enter to send · Shift + Enter for a new line"}
              </small>
            </footer>
          </>
        )}
      </main>
    </div>
  );
}
createRoot(document.getElementById("root")).render(<App />);
