"use client";

import { useRef, useState } from "react";
import {
  ArrowRight,
  CheckCircle2,
  ListChecks,
  MessageCircleQuestion,
} from "lucide-react";
import {
  api,
  sendJson,
  type AskResult,
} from "../lib/api";
import { ReceiptButton } from "./Receipt";
import { errorMessage } from "../lib/errorMessage";

const examples = [
  "Aslam ka kitna udhaar baqi hai?",
  "Doodh ka stock kitna hai?",
  "How many bottles of milk were sold today?",
];
const statuses = {
  answered: "Answered",
  clarify: "Clarification needed",
  partial: "Partial answer",
  unsupported: "Unsupported question",
};

function periodLabel(start?: string | null, end?: string | null) {
  if (!end) return start ? `From ${start}` : "";
  // Reporting intervals end at the start of the following business date.
  const lastDay = new Date(`${end}T00:00:00Z`);
  lastDay.setUTCDate(lastDay.getUTCDate() - 1);
  const through = lastDay.toISOString().slice(0, 10);
  if (!start) return `Through ${through}`;
  return start === through ? `On ${start}` : `From ${start} through ${through}`;
}

export function Questions({ token }: { token: string }) {
  const [question, setQuestion] = useState("");
  const [reply, setReply] = useState("");
  const [result, setResult] = useState<{
    question: string;
    data: AskResult;
    clarification?: string;
  } | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const pending = useRef(false);
  function editQuestion(words: string) {
    setQuestion(words);
    setReply("");
    setError("");
    setResult(null);
  }

  async function ask(
    submitted: string,
    followup?: { selection?: string; reply?: string; continuation?: string },
  ) {
    if (pending.current || !submitted) return;
    pending.current = true;
    setBusy(true);
    setError("");
    if (!followup) setResult(null);
    try {
      const data = await api<AskResult>(
        token,
        "/api/ask",
        sendJson("POST", { question: submitted, ...followup }),
      );
      const clarification = followup?.reply || result?.data.choices?.find(
        (choice) => choice.id === followup?.selection,
      )?.name;
      setReply("");
      setResult({ question: submitted, data, clarification });
    } catch (askError) {
      setError(errorMessage(askError));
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
        <form className="stack" onSubmit={(event) => {
          event.preventDefault();
          void ask(question.trim());
        }}>
          <label className="field">
            Your question
            <textarea
              rows={3}
              dir="auto"
              value={question}
              disabled={busy}
              placeholder="Ask about stock, item sales or a customer’s balance…"
              onChange={(event) => editQuestion(event.target.value)}
              required
            />
          </label>
          <div
            className="question-examples"
            role="group"
            aria-label="Example questions"
          >
            {examples.map((example) => (
              <button
                className="btn quiet"
                type="button"
                key={example}
                disabled={busy}
                onClick={() => editQuestion(example)}
              >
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
            <button
              className="btn primary"
              type="submit"
              disabled={busy || !question.trim()}
            >
              {busy ? "Checking entries…" : "Ask question"}
              <ArrowRight size={16} aria-hidden="true" />
            </button>
          </div>
        </form>
      </section>
      {result && (
        <section className="card stack" aria-live="polite">
          <div className="card-head">
            <h2 className="section-title">{statuses[result.data.status]}</h2>
            {result.data.status === "answered" ? (
              <CheckCircle2 size={22} aria-hidden="true" />
            ) : (
              <ListChecks size={22} aria-hidden="true" />
            )}
          </div>
          <p className="eyebrow" dir="auto">{result.question}</p>
          {result.clarification && (
            <p dir="auto">Your clarification: {result.clarification}</p>
          )}
          <p dir="auto">{result.data.answer}</p>
          {result.data.status === "clarify" && !!result.data.choices?.length && (
            <div className="toolbar" role="group" aria-label="Clarification choices">
              {result.data.choices.map((choice) => (
                <button
                  className="btn secondary"
                  type="button"
                  key={choice.id}
                  disabled={busy}
                  onClick={() => void ask(result.question, {
                    selection: choice.id,
                    continuation: result.data.continuation,
                  })}
                >
                  {choice.name}
                </button>
              ))}
            </div>
          )}
          {result.data.status === "clarify" && result.data.continuation && result.data.followup_prompt && (
            <form className="stack" onSubmit={(event) => {
              event.preventDefault();
              const words = reply.trim();
              if (!words) return;
              const choice = result.data.choices?.find((item) => item.name === words);
              void ask(result.question, {
                ...(choice ? { selection: choice.id } : { reply: words }),
                continuation: result.data.continuation,
              });
            }}>
              <label className="field">
                {result.data.followup_prompt === result.data.answer
                  ? "Your clarification"
                  : result.data.followup_prompt}
                <input
                  value={reply}
                  dir="auto"
                  aria-label="Your clarification"
                  maxLength={240}
                  disabled={busy}
                  required
                  onChange={(event) => setReply(event.target.value)}
                />
              </label>
              <div>
                <button type="submit" className="btn secondary" disabled={busy || !reply.trim()}>
                  Send clarification
                </button>
              </div>
            </form>
          )}
          <div className="toolbar">
            {result.data.mode === "groq" && <span className="badge">Groq · interpreted question</span>}
            {result.data.as_of && (
              <span className="badge">
                Shop date{" "}
                <time dateTime={result.data.as_of}>{result.data.as_of}</time>
              </span>
            )}
          </div>
          {(result.data.start || result.data.end) && (
            <p>{periodLabel(result.data.start, result.data.end)}</p>
          )}
          {result.data.evidence.length > 0 && (
            <div>
              <h3>Supporting event IDs</h3>
              {result.data.evidence_truncated && (
                <p className="notice">
                  The total includes all matching receipts. The list shows the
                  eight most recent.
                </p>
              )}
              <ul className="evidence-list">
                {result.data.evidence.map((item) => (
                  <li key={item}>
                    <ReceiptButton token={token} eventId={item} />
                  </li>
                ))}
              </ul>
            </div>
          )}
        </section>
      )}
    </div>
  );
}
