"use client";

import { useRef, useState } from "react";
import { ArrowRight, MessageCircleQuestion } from "lucide-react";
import { api, ApiError, sendJson, type AskAnswer } from "../lib/api";
import { askBody, refusalLines, statusTitles } from "../lib/ask";
import { errorMessage } from "../lib/errorMessage";
import { FigureCard } from "./FigureCard";
import { Entries, type Drill } from "./Reports";

const examples = [
  "Aslam se abhi kitne paise lene hain?",
  "doodh kitna bacha hai?",
  "is mahine ki total sale kitni hai?",
];

// The Ask panel (Phase 4 plan, step 19). The thread token is kept in memory only, never in browser storage.
export function AskPanel({ token }: { token: string }) {
  const [question, setQuestion] = useState("");
  const [reply, setReply] = useState("");
  const [turns, setTurns] = useState<{ question: string; answer: AskAnswer }[]>([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [drill, setDrill] = useState<Drill | null>(null);
  const pending = useRef(false);
  const last = turns.length ? turns[turns.length - 1].answer : null;

  async function send(words: string, thread?: { continuation: string; selection?: string }) {
    if (pending.current || !words) return;
    pending.current = true;
    setBusy(true);
    setError("");
    try {
      let answer: AskAnswer;
      try {
        answer = await api<AskAnswer>(token, "/api/ask", sendJson("POST", askBody(words, thread)));
      } catch (cause) {
        // An expired thread (409) is not the question's fault: ask it again on its own.
        if (!(thread && !thread.selection && cause instanceof ApiError && cause.status === 409)) throw cause;
        thread = undefined;
        answer = await api<AskAnswer>(token, "/api/ask", sendJson("POST", askBody(words)));
      }
      const turn = { question: words, answer };
      setTurns((earlier) => [...(thread ? earlier : []), turn].slice(-5));
      setReply("");
      setDrill(null);
    } catch (cause) {
      setError(errorMessage(cause));
    } finally {
      pending.current = false;
      setBusy(false);
    }
  }

  return (
    <div className="stack">
      <section className="card">
        <div className="card-head">
          <h2 className="section-title">Ask about your books</h2>
          <MessageCircleQuestion size={22} aria-hidden="true" />
        </div>
        <form
          className="stack"
          onSubmit={(event) => {
            event.preventDefault();
            // A follow-up ("aur Islam ka?") needs the earlier turns: the thread token goes with every question.
            void send(question.trim(), last ? { continuation: last.continuation } : undefined);
          }}
        >
          <label className="field">
            Your question
            <textarea
              rows={3}
              dir="auto"
              value={question}
              disabled={busy}
              placeholder="Ask about a balance, stock, sales, purchases or profit…"
              onChange={(event) => setQuestion(event.target.value)}
              required
            />
          </label>
          <div className="question-examples" role="group" aria-label="Example questions">
            {examples.map((example) => (
              <button className="btn quiet" type="button" key={example} disabled={busy} onClick={() => setQuestion(example)}>
                {example}
              </button>
            ))}
          </div>
          {error && (
            <p className="error" role="alert">
              {error}
            </p>
          )}
          <div>
            <button className="btn primary" type="submit" disabled={busy || !question.trim()}>
              {busy ? "Reading your books…" : "Ask"}
              <ArrowRight size={16} aria-hidden="true" />
            </button>
          </div>
          {busy && (
            <p role="status" className="eyebrow">
              Reading your books… A busy minute can take longer while Ask waits for the model&apos;s allowance.
            </p>
          )}
        </form>
      </section>
      {turns.map(({ question: asked, answer }, index) => (
        <section className="card stack" aria-live="polite" aria-label="Answer" key={index}>
          <div className="card-head">
            <h2 className="section-title">{statusTitles[answer.status]}</h2>
          </div>
          <p className="eyebrow" dir="auto">
            {asked}
          </p>
          {answer.marker && (
            <p className="notice" role="note">
              {answer.marker}
            </p>
          )}
          {answer.reply_error ? (
            <p className="error">{answer.reply_error}</p>
          ) : (
            answer.reply && <p dir="auto">{answer.reply}</p>
          )}
          {answer.status === "refused" && answer.refuse_reason && <p>{refusalLines[answer.refuse_reason]}</p>}
          {answer.passages.length > 0 && (
            <p className="eyebrow">From help: {answer.passages.map((passage) => passage.title).join(", ")}</p>
          )}
          {answer.figures.length > 0 && (
            <div className="stack" aria-label="Figures">
              {answer.figures.map((card) => (
                <FigureCard key={card.label} card={card} onDrill={setDrill} />
              ))}
            </div>
          )}
          {answer === last && answer.status === "clarify" && (
            <>
              {answer.options.length > 0 && (
                <div className="toolbar" role="group" aria-label="Choices">
                  {answer.options.map((option) => (
                    <button
                      className="btn secondary"
                      type="button"
                      key={option.label}
                      disabled={busy}
                      onClick={() => void send(option.name, { continuation: answer.continuation, selection: option.label })}
                    >
                      {option.name}
                    </button>
                  ))}
                </div>
              )}
              <form
                className="stack"
                onSubmit={(event) => {
                  event.preventDefault();
                  void send(reply.trim(), { continuation: answer.continuation });
                }}
              >
                <label className="field">
                  Your reply
                  <input
                    value={reply}
                    dir="auto"
                    maxLength={300}
                    disabled={busy}
                    required
                    onChange={(event) => setReply(event.target.value)}
                  />
                </label>
                <div>
                  <button type="submit" className="btn secondary" disabled={busy || !reply.trim()}>
                    Send reply
                  </button>
                </div>
              </form>
            </>
          )}
          <p className="eyebrow">
            Shop date <time dateTime={answer.as_of}>{answer.as_of}</time>
          </p>
        </section>
      ))}
      {drill && <Entries token={token} drill={drill} active tick={0} onClear={() => setDrill(null)} />}
    </div>
  );
}
