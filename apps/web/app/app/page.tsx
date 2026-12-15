"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import Image from "next/image";
import {
  ArrowRight,
  ChevronRight,
  ClipboardList,
  Eye,
  EyeOff,
  KeyRound,
  LayoutDashboard,
  LibraryBig,
  LogOut,
  MessageCircle,
  ReceiptText,
  Undo2,
  BarChart3,
  Store,
  Wallet,
  BookOpenText,
} from "lucide-react";
import Adjust, { pendingTask } from "../../components/Adjust";
import Capture from "../../components/Capture";
import OtherEntries from "../../components/OtherEntries";
import Overview from "../../components/Overview";
import Reports from "../../components/Reports";
import Statements from "../../components/Statements";
import { ReceiptActions, type Task } from "../../components/Receipt";
import { Balances } from "../../components/Balances";
import { Catalogue } from "../../components/Catalogue";
import { AskPanel } from "../../components/AskPanel";
import { api, type Catalog, type Summary } from "../../lib/api";

const pages = [
  {
    id: "overview",
    name: "Overview",
    heading: "Shop overview",
    icon: LayoutDashboard,
  },
  { id: "capture", name: "New entry", heading: "New entry", icon: ReceiptText },
  {
    id: "entries",
    name: "Other entries",
    heading: "Other entries",
    icon: ClipboardList,
  },
  {
    id: "catalogue",
    name: "Catalogue",
    heading: "Shop catalogue",
    icon: LibraryBig,
  },
  {
    id: "balances",
    name: "Balances",
    heading: "Ledger balances",
    icon: Wallet,
  },
  {
    id: "statements",
    name: "Statements",
    heading: "Party statements",
    icon: BookOpenText,
  },
  {
    id: "reports",
    name: "Reports",
    heading: "Reports",
    icon: BarChart3,
  },
  {
    id: "adjust",
    name: "Returns and corrections",
    heading: "Returns and corrections",
    icon: Undo2,
  },
  {
    id: "questions",
    name: "Ask Enterlogue",
    heading: "Ask Enterlogue",
    icon: MessageCircle,
  },
] as const;
type View = (typeof pages)[number]["id"];
type Shop = { token: string; catalog: Catalog; summary: Summary };
const sessionKey = "enterlogue.shop-token";

function Brand() {
  return (
    <Image
      className="brand"
      src="/brand/enterlogue.svg"
      alt="Enterlogue"
      width={2150}
      height={478}
      priority
      unoptimized
    />
  );
}
async function readShop(token: string): Promise<Shop> {
  const [catalog, summary] = await Promise.all([
    api<Catalog>(token, "/api/catalog"),
    api<Summary>(token, "/api/summary"),
  ]);
  return { token, catalog, summary };
}

export default function Home() {
  const [shop, setShop] = useState<Shop | null>(null);
  const [token, setToken] = useState("");
  const [busy, setBusy] = useState(false);
  const [visible, setVisible] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let stored: string | null = null;
    try {
      stored = sessionStorage.getItem(sessionKey);
    } catch {}
    if (!stored) return;
    let active = true;
    setBusy(true);
    readShop(stored)
      .then((data) => {
        if (active) setShop(data);
      })
      .catch((e) => {
        if (active)
          setError(
            e instanceof Error ? e.message : "Could not reopen this shop.",
          );
      })
      .finally(() => {
        if (active) setBusy(false);
      });
    return () => {
      active = false;
    };
  }, []);

  async function connect(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (busy || !token.trim()) return;
    const credential = token.trim();
    setBusy(true);
    setError("");
    try {
      const data = await readShop(credential);
      setShop(data);
      setToken("");
      setVisible(false);
      try {
        sessionStorage.setItem(sessionKey, credential);
      } catch {}
    } catch (failure) {
      setError(
        failure instanceof Error
          ? failure.message
          : "Could not connect to the shop.",
      );
    } finally {
      setBusy(false);
    }
  }
  function disconnect() {
    try {
      sessionStorage.removeItem(sessionKey);
    } catch {}
    setShop(null);
    setError("");
  }
  if (shop)
    return (
      <Workspace key={shop.token} initial={shop} disconnect={disconnect} />
    );
  return (
    <div className="welcome">
      <header className="welcome-header">
        {/* The landing page is a static file outside the app router, so this is a plain link. */}
        <a href="/" aria-label="Enterlogue home">
          <Brand />
        </a>
        <span className="local-tag">Local workspace</span>
      </header>
      <main className="welcome-layout">
        <section className="welcome-form">
          <p className="eyebrow">
            <span className="short-rule" />
            Shop workspace
          </p>
          <h1>
            Open your
            <br />
            <em>shop ledger.</em>
          </h1>
          <p className="welcome-intro">
            Enter your shop token to record sales, track stock and keep your
            khata up to date.
          </p>
          <form onSubmit={connect} className="stack">
            <label className="field" htmlFor="shop-token">
              Shop token
            </label>
            <div className="token-input">
              <KeyRound size={18} aria-hidden="true" />
              <input
                id="shop-token"
                type={visible ? "text" : "password"}
                value={token}
                onChange={(e) => setToken(e.target.value)}
                placeholder="Enter your shop token"
                required
                autoComplete="off"
                spellCheck={false}
                disabled={busy}
              />
              <button
                type="button"
                aria-label={visible ? "Hide token" : "Show token"}
                onClick={() => setVisible(!visible)}
              >
                {visible ? <EyeOff size={18} /> : <Eye size={18} />}
              </button>
            </div>
            {error && (
              <p className="error" role="alert">
                {error}
              </p>
            )}
            <button
              className="btn primary connect"
              type="submit"
              disabled={busy}
            >
              {busy ? "Connecting…" : "Open workspace"}
              <ArrowRight size={17} />
            </button>
          </form>
          <p className="token-help">
            Use the token provided during shop setup.
          </p>
        </section>
        <figure className="shop-plate">
          <div className="plate-label">
            <Store size={16} /> Kiryana ledger
          </div>
          <Image
            src="/shopfront.webp"
            alt="Illustrated kiryana shop with a green awning, produce crates and a weighing scale"
            width={1080}
            height={1080}
            priority
            unoptimized
          />
          <figcaption>
            <span>Shop books</span>
            <span>PKR · Pakistan</span>
          </figcaption>
        </figure>
      </main>
    </div>
  );
}

function Workspace({
  initial,
  disconnect,
}: {
  initial: Shop;
  disconnect: () => void;
}) {
  const [data, setData] = useState(initial);
  const [view, setView] = useState<View>("overview");
  const [returnToDraft, setReturnToDraft] = useState(false);
  // What was asked of a posted entry (return items, correct it). The key makes each request a new card.
  const [task, setTask] = useState<(Task & { key: number }) | null>(() => {
    const pending = pendingTask();
    return pending && { ...pending, key: 0 };
  });
  const [catalogueKind, setCatalogueKind] = useState<"product" | "party">("product");
  const [refreshError, setRefreshError] = useState("");
  const [refreshing, setRefreshing] = useState(false);
  const refreshId = useRef(0);
  async function refresh() {
    const version = ++refreshId.current;
    setRefreshing(true);
    try {
      const updated = await readShop(initial.token);
      if (version === refreshId.current) {
        setData(updated);
        setRefreshError("");
      }
    } catch (error) {
      if (version === refreshId.current)
        setRefreshError(
          "Could not refresh shop totals. " +
            (error instanceof Error ? error.message : "Try again."),
        );
      throw error;
    } finally {
      if (version === refreshId.current) setRefreshing(false);
    }
  }
  const selected = pages.find((page) => page.id === view)!;
  const mainHeading = useRef<HTMLHeadingElement>(null);
  function navigate(target: View) {
    if (target !== "catalogue") setReturnToDraft(false);
    setView(target);
    window.scrollTo({ top: 0 });
    requestAnimationFrame(() =>
      mainHeading.current?.focus({ preventScroll: true }),
    );
  }
  function startTask(next: Task) {
    setTask((current) => ({ ...next, key: (current?.key ?? 0) + 1 }));
    navigate("adjust");
  }
  return (
    <ReceiptActions.Provider value={startTask}>
      <div className="workspace">
        <a className="skip-link" href="#main">
          Skip to workspace
        </a>
        <aside className="sidebar">
          <Brand />
          <div className="side-shop">
            <span className="shop-symbol">
              <Store size={20} />
            </span>
            <div>
              <strong>Shop ledger</strong>
              <small>
                <i />
                Connected
              </small>
            </div>
          </div>
          <p className="nav-label">Workspace</p>
          <nav aria-label="Workspace">
            {pages.map(({ id, name, icon: Icon }) => (
              <button
                type="button"
                key={id}
                aria-current={id === view ? "page" : undefined}
                className={id === view ? "nav-link active" : "nav-link"}
                onClick={() => navigate(id)}
              >
                <Icon size={18} />
                <span>{name}</span>
              </button>
            ))}
          </nav>
          <button className="sign-out" onClick={disconnect}>
            <LogOut size={17} />
            Disconnect
          </button>
        </aside>
        <div className="workspace-body">
          <header className="topbar">
            <span>
              <Store size={16} />
              Workspace <ChevronRight size={13} />{" "}
              <strong>{selected.name}</strong>
            </span>
            <span className="top-currency">
              PKR <b>·</b> Asia/Karachi
            </span>
          </header>
          <main id="main" className="content">
            <header className="page-heading">
              <h1 tabIndex={-1} ref={mainHeading}>
                {selected.heading}
              </h1>
            </header>
            {refreshError && (
              <div className="error" role="alert">
                {refreshError}{" "}
                <button
                  className="btn quiet"
                  disabled={refreshing}
                  onClick={() => void refresh().catch(() => {})}
                >
                  Retry refresh
                </button>
              </div>
            )}
            <div hidden={view !== "overview"}>
              <Overview summary={data.summary} navigate={navigate} />
            </div>
            <div hidden={view !== "capture"}>
              <Capture
                active={view === "capture"}
                token={data.token}
                catalog={data.catalog}
                onOpenCatalogue={() => {
                  setCatalogueKind("product");
                  setReturnToDraft(true);
                  navigate("catalogue");
                }}
                onPosted={() => void refresh().catch(() => {})}
              />
            </div>
            <div hidden={view !== "entries"}>
              <OtherEntries
                token={data.token}
                catalog={data.catalog}
                onPosted={() => void refresh().catch(() => {})}
              />
            </div>
            <div hidden={view !== "catalogue"}>
              {returnToDraft && (
                <button type="button" className="btn secondary" onClick={() => navigate("capture")}>
                  Return to draft
                </button>
              )}
              <Catalogue
                kind={catalogueKind}
                setKind={setCatalogueKind}
                token={data.token}
                catalog={data.catalog}
                onChanged={refresh}
              />
            </div>
            <div hidden={view !== "balances"}>
              <Balances token={data.token} summary={data.summary} />
            </div>
            <div hidden={view !== "statements"}>
              <Statements
                active={view === "statements"}
                token={data.token}
                parties={data.catalog.parties}
                onChanged={refresh}
              />
            </div>
            <div hidden={view !== "reports"}>
              <Reports token={data.token} active={view === "reports"} />
            </div>
            <div hidden={view !== "adjust"}>
              <Adjust
                key={task?.key}
                token={data.token}
                catalog={data.catalog}
                task={task}
                onPosted={() => void refresh().catch(() => {})}
                onDone={() => setTask(null)}
              />
            </div>
            <div hidden={view !== "questions"}>
              <AskPanel token={data.token} />
            </div>
          </main>
        </div>
      </div>
    </ReceiptActions.Provider>
  );
}
