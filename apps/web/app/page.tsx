"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import {
  ArrowDownToLine,
  ArrowLeft,
  ArrowRight,
  ArrowUpRight,
  BookOpen,
  Check,
  CheckCheck,
  ChevronDown,
  ChevronRight,
  ClipboardCheck,
  Clock3,
  FileCheck2,
  FileText,
  Files,
  FolderOpen,
  GitBranch,
  History,
  Info,
  Layers3,
  LoaderCircle,
  LogOut,
  MoreHorizontal,
  Package,
  Plus,
  Search,
  Settings2,
  ShieldCheck,
  SlidersHorizontal,
  Sparkles,
  Upload,
  X,
  AlertTriangle,
  ExternalLink,
  PanelLeftClose,
  Play,
  RefreshCw,
  LayoutGrid,
  List,
} from "lucide-react";
import type { Case, Doc, Fact, Fields, Session, User } from "../lib/types";
import type { RevisionInput } from "../lib/api-contracts";
import { EvidenceGraph, MemoryGlyph } from "../lib/identity";

const readable = (value: string) => value.replaceAll("_", " ");
const units = ["case", "each", "carton", "pallet", "kg"];
const pluralUnits: Record<string, string> = {
  case: "cases",
  carton: "cartons",
  pallet: "pallets",
};
const tabLabels: Record<string, string> = {
  Evidence: "1 Review",
  Reconciliation: "2 Compare",
  Packet: "3 Export",
  Activity: "Activity",
};
const quantityLabel = (quantity: string | null, unit: string) => {
  if (quantity === null) return "Unknown";
  const label = quantity === "1" ? unit : pluralUnits[unit] || unit;
  return `${quantity} ${label}`;
};
const badges: Record<string, string> = {
  draft: "neutral",
  processing: "neutral",
  needs_review: "amber",
  ready_for_approval: "teal",
  approved: "teal",
  published: "teal",
  approved_local: "amber",
  candidate: "neutral",
  reopened: "amber",
  superseded: "neutral",
};
function Badge({ value, label }: { value: string; label?: string }) {
  return (
    <span className={`badge ${badges[value] || "neutral"}`}>
      <span className="status-dot" />
      {label || readable(value)}
    </span>
  );
}
function CaseStatus({ value }: { value: Case }) {
  if (value.approval) return <Badge value="approved" label="Packet approved" />;
  if (value.result?.status === "insufficient_evidence")
    return <Badge value="needs_review" label="Needs more evidence" />;
  if (value.result?.status === "resolved") {
    const balanced = value.result.findings.some((f) => f.type === "balanced");
    return (
      <Badge
        value={balanced ? "approved" : "needs_review"}
        label={balanced ? "Quantities match" : "Difference recorded"}
      />
    );
  }
  const labels: Record<string, string> = {
    draft: "Add documents",
    processing: "Reading documents",
    needs_review: "Review fields",
    reopened: "Review updated fields",
  };
  return <Badge value={value.state} label={labels[value.state]} />;
}
function Empty({ title, detail }: { title: string; detail: string }) {
  return (
    <div className="empty">
      <FolderOpen size={30} />
      <h3>{title}</h3>
      <p>{detail}</p>
    </div>
  );
}
function Modal({
  title,
  subtitle,
  children,
  close,
  wide = false,
}: {
  title: string;
  subtitle?: string;
  children: React.ReactNode;
  close: () => void;
  wide?: boolean;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    dialog.current?.showModal();
    return () => dialog.current?.close();
  }, []);
  return (
    <dialog
      ref={dialog}
      className={wide ? "modal wide" : "modal"}
      onCancel={close}
    >
      <header>
        <div>
          <h2>{title}</h2>
          {subtitle && <p>{subtitle}</p>}
        </div>
        <button className="icon-btn" onClick={close} aria-label="Close dialog">
          <X size={18} />
        </button>
      </header>
      {children}
    </dialog>
  );
}

export default function Desk() {
  const [session, setSession] = useState<Session | null>(null),
    [cases, setCases] = useState<Case[]>([]),
    [current, setCurrent] = useState<Case | null>(null),
    [facts, setFacts] = useState<Fact[]>([]);
  const [nav, setNav] = useState("cases"),
    [tab, setTab] = useState("Evidence"),
    [selected, setSelected] = useState(""),
    [query, setQuery] = useState(""),
    [filter, setFilter] = useState("all");
  const [caseView, setCaseView] = useState<"cards" | "table">("cards");
  const [busy, setBusy] = useState(false),
    [boot, setBoot] = useState(true),
    [error, setError] = useState(""),
    [notice, setNotice] = useState(""),
    [modal, setModal] = useState("");
  const [activity, setActivity] = useState<Record<string, unknown>[]>([]),
    [integration, setIntegration] = useState<Record<string, unknown> | null>(
      null,
    ),
    [anchor, setAnchor] = useState("");
  const [ack, setAck] = useState(false),
    [original, setOriginal] = useState(false);
  const api = useCallback(
    async <T,>(path: string, method = "GET", body?: unknown): Promise<T> => {
      const form = body instanceof FormData;
      const response = await fetch(`/api${path}`, {
        method,
        headers: {
          ...(form ? {} : { "Content-Type": "application/json" }),
          ...(session?.csrf ? { "X-CSRF-Token": session.csrf } : {}),
        },
        body:
          body === undefined ? undefined : form ? body : JSON.stringify(body),
        cache: "no-store",
      });
      if (!response.ok) {
        let detail;
        try {
          const r = await response.json();
          detail =
            typeof r.detail === "string" ? r.detail : JSON.stringify(r.detail);
        } catch {
          detail = await response.text().catch(() => response.statusText);
        }
        throw new Error(detail || `Request failed (${response.status})`);
      }
      return response.json();
    },
    [session?.csrf],
  );
  const load = useCallback(
    async (id?: string) => {
      const [list, knowledge] = await Promise.all([
        api<Case[]>("/cases"),
        api<Fact[]>("/facts"),
      ]);
      setCases(list);
      setFacts(knowledge);
      if (id) {
        const value = await api<Case>(`/cases/${id}`);
        setCurrent(value);
        setSelected((old) =>
          value.sources.some((x) => x.id === old)
            ? old
            : value.sources[0]?.id || "",
        );
      }
    },
    [api],
  );
  useEffect(() => {
    fetch("/api/session")
      .then((r) => {
        if (!r.ok)
          throw new Error("API unavailable. Start the API and PostgreSQL.");
        return r.json();
      })
      .then(setSession)
      .catch((e) => setError(e.message))
      .finally(() => setBoot(false));
  }, []);
  useEffect(() => {
    if (session?.user) load().catch((e) => setError(e.message));
  }, [session?.user?.workspace_id, session?.user?.role, load]);
  useEffect(() => {
    if (!current?.jobs?.some((j) => ["queued", "running"].includes(j.status)))
      return;
    const timer = setInterval(
      () => load(current.id).catch((e) => setError(e.message)),
      1500,
    );
    return () => clearInterval(timer);
  }, [current?.id, current?.jobs, load]);
  useEffect(() => {
    if (!current || tab !== "Activity") return;
    api<Record<string, unknown>[]>(`/cases/${current.id}/activity`)
      .then(setActivity)
      .catch((e) => setError(e.message));
  }, [current?.id, current?.revision, tab, api]);
  useEffect(() => {
    if (nav === "settings" || nav === "evaluation")
      api<Record<string, unknown>>("/integration")
        .then(setIntegration)
        .catch((e) => setError(e.message));
  }, [nav, api]);
  useEffect(() => {
    if (!notice) return;
    const timer = setTimeout(() => setNotice(""), 6000);
    return () => clearTimeout(timer);
  }, [notice]);
  useEffect(() => {
    window.scrollTo({ top: 0, behavior: "instant" });
  }, [current?.id, nav]);
  async function action(fn: () => Promise<void>) {
    setBusy(true);
    setError("");
    try {
      await fn();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Request failed");
    } finally {
      setBusy(false);
    }
  }
  async function login(role: User["role"], workspace = "demo-north") {
    const response = await fetch("/api/session", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ role, workspace }),
    });
    if (!response.ok) throw new Error("Unable to start demo session");
    const next = await response.json();
    setSession(next);
  }
  async function openCase(id: string) {
    await action(async () => {
      await load(id);
      setNav("cases");
      setTab("Evidence");
      setAnchor("");
      setOriginal(false);
      setAck(false);
    });
  }
  async function reconcile() {
    if (!current) return;
    const input: RevisionInput = { revision: current.revision };
    await action(async () => {
      const next = await api<Case>(
        `/cases/${current.id}/reconcile`,
        "POST",
        input,
      );
      setCurrent(next);
      setTab("Reconciliation");
      await load(current.id);
      setNotice(
        "Reconciliation saved with a new session and exact rule results.",
      );
    });
  }
  async function approvePacket() {
    if (!current) return;
    await action(async () => {
      await api(`/cases/${current.id}/approve`, "POST", {
        revision: current.revision,
        acknowledge_unknowns: ack,
      });
      await load(current.id);
      setNotice("Immutable revision approved. PDF and JSON are ready.");
      setTab("Packet");
    });
  }
  const user = session?.user;
  const doc = current?.sources.find((x) => x.id === selected);
  const filtered = cases.filter(
    (c) =>
      (filter === "all" || c.state === filter) &&
      `${c.reference} ${c.title} ${c.fields.scope.shipment_ref} ${c.fields.scope.supplier_id}`
        .toLowerCase()
        .includes(query.toLowerCase()),
  );
  const pending = cases.filter((c) =>
    ["needs_review", "reopened", "processing"].includes(c.state),
  ).length;
  const published = facts.filter((f) => f.status === "published").length;
  const needsFieldReview =
    !!current &&
    (!current.fields.fields_reviewed ||
      current.fields.receipts.some((r) => !r.reviewed));

  if (boot)
    return (
      <div className="boot">
        <LoaderCircle className="spin" /> Opening the operations desk…
      </div>
    );
  if (!session?.user)
    return (
      <main className="welcome">
        <div className="welcome-art">
          <div className="brand">
            <span className="brand-mark">
              <MemoryGlyph />
            </span>
            Delivery Memory
          </div>
          <div className="welcome-copy">
            <span className="eyebrow">
              DELIVERY REVIEWS FOR OPERATIONS TEAMS
            </span>
            <h1>
              Check what was sent.
              <br />
              <em>See what arrived.</em>
            </h1>
            <p>
              Compare dispatch records with delivery receipts. Review any
              quantity differences, then export a packet with the supporting
              evidence.
            </p>
            <div className="welcome-line">
              <FileText />
              <span>Source-linked evidence</span>
              <span className="line" />
              <ShieldCheck />
              <span>Human-approved knowledge</span>
            </div>
            <EvidenceGraph />
          </div>
          <small>CONTEXTCON 2027 · DELIVERY MEMORY</small>
        </div>
        <section className="welcome-form">
          <span className="eyebrow">YOUR OPERATIONS DESK</span>
          <h2>Start with a sample delivery.</h2>
          <p>
            Four fictional cases are ready to explore. Open a case, confirm its
            documents, and check whether the recorded quantities match.
          </p>
          <div className="mode-callout">
            <Info size={18} />
            <div>
              <strong>
                {session?.hosted_demo
                  ? "Your isolated demo"
                  : "Local demonstration"}
              </strong>
              <p>
                {session?.hosted_demo
                  ? "Your own 24-hour fictional demo. Sample documents only. "
                  : ""}
                Fixture agents and persistent fixture memory. No live Meko or
                model activity is claimed.
              </p>
            </div>
          </div>
          <button
            className="btn primary large"
            disabled={busy}
            onClick={() => action(() => login("reviewer"))}
          >
            Open the review desk <ArrowRight size={17} />
          </button>
          <p className="small muted">
            {session?.hosted_demo
              ? "Starts your own reviewer session, available for 24 hours."
              : "Starts a local reviewer session."}{" "}
            You can switch to approver inside the desk. Synthetic data only.
          </p>
          {error && (
            <div role="alert" className="error">
              {error}
            </div>
          )}
        </section>
      </main>
    );

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <a
          className="brand"
          aria-label="Delivery Memory home"
          href="#"
          onClick={(e) => {
            e.preventDefault();
            setCurrent(null);
            setNav("cases");
          }}
        >
          <span className="brand-mark">
            <MemoryGlyph />
          </span>
          <span>
            Delivery
            <br />
            <strong>Memory</strong>
          </span>
        </a>
        <div className="workspace">
          <span className="workspace-icon">S</span>
          <div>
            <strong>Sandstone Supply</strong>
            <small>
              {session.user.workspace_id.endsWith("-north")
                ? "North workspace"
                : "South workspace"}
            </small>
          </div>
          <ChevronDown size={14} />
        </div>
        <div className="nav-label">WORKSPACE</div>
        <nav>
          {[
            {
              id: "cases",
              icon: FolderOpen,
              label: "Investigations",
              count: cases.length,
            },
            {
              id: "knowledge",
              icon: BookOpen,
              label: "Shared knowledge",
              count: published,
            },
            {
              id: "evaluation",
              icon: SlidersHorizontal,
              label: "Demo & evaluation",
            },
            { id: "settings", icon: Settings2, label: "Settings" },
          ].map((n) => (
            <button
              key={n.id}
              aria-label={n.label}
              className={`nav-item ${nav === n.id ? "active" : ""}`}
              onClick={() => {
                setNav(n.id);
                if (n.id === "cases") setCurrent(null);
              }}
            >
              <n.icon size={18} />
              <span>{n.label}</span>
              {n.count !== undefined && (
                <small>{n.count.toString().padStart(2, "0")}</small>
              )}
            </button>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <div className="memory-note">
            <GitBranch size={17} />
            <strong>Context with a source.</strong>
            <p>Every reused fact has a scope, an approval and a paper trail.</p>
          </div>
          <div className="mode-label">
            <span className="status-dot" />
            {session.context_mode === "fixture"
              ? "Fixture memory"
              : session.context_mode === "live"
                ? "Live configured"
                : "Memory unavailable"}
            <Info size={13} />
          </div>
          <button
            className="profile"
            title="End demo session"
            onClick={() =>
              action(async () => {
                await api("/session", "DELETE");
                setSession({ ...session, user: null });
                setCurrent(null);
              })
            }
          >
            <span className="avatar">DO</span>
            <span>
              <strong>Demo operator</strong>
              <small>{session.user.role}</small>
            </span>
            <LogOut size={15} />
          </button>
        </div>
      </aside>
      <div className="main-shell">
        <header className="topbar">
          <div className="breadcrumb">
            Workspace <ChevronRight size={12} />
            <strong>
              {nav === "cases"
                ? "Investigations"
                : nav === "knowledge"
                  ? "Shared knowledge"
                  : nav === "evaluation"
                    ? "Demo & evaluation"
                    : "Settings"}
            </strong>
            {current && nav === "cases" && (
              <>
                <ChevronRight size={12} />
                <span>{current.reference}</span>
              </>
            )}
          </div>
          <div className="top-actions">
            <span className="synthetic">
              <span />
              Synthetic data
            </span>
            <div className="role-select">
              <ShieldCheck size={14} />
              <select
                aria-label="Demo session role"
                value={session.user.role}
                onChange={(e) =>
                  action(() => login(e.target.value as User["role"]))
                }
              >
                <option value="reviewer">Reviewer</option>
                <option value="approver">Approver</option>
              </select>
            </div>
          </div>
        </header>
        {error && (
          <div className="error-banner" role="alert">
            <AlertTriangle size={17} />
            <span>{error}</span>
            <button onClick={() => setError("")} aria-label="Dismiss error">
              <X size={16} />
            </button>
          </div>
        )}
        {notice && (
          <div className="toast" role="status">
            <CheckCheck size={17} />
            {notice}
          </div>
        )}
        <main className="content" aria-busy={busy}>
          {nav === "cases" && !current && (
            <>
              <section
                className="desk-hero"
                aria-label="What Delivery Memory does"
              >
                <div className="hero-copy">
                  <span className="eyebrow">
                    DELIVERY MEMORY / EVIDENCE-BASED DELIVERY REVIEWS
                  </span>
                  <h2>
                    Do the delivery
                    <br />
                    <span>quantities match?</span>
                  </h2>
                  <p>
                    Compare dispatch records with delivery receipts. Review the
                    differences, then export a packet linked to the evidence.
                  </p>
                </div>
                <ol className="review-guide" aria-label="How a review works">
                  <li>
                    <span className="guide-number">01</span>
                    <div>
                      <strong>Add documents</strong>
                      <p>Dispatch record and delivery receipts</p>
                    </div>
                    <FileText size={18} />
                  </li>
                  <li>
                    <span className="guide-number">02</span>
                    <div>
                      <strong>Review quantities</strong>
                      <p>Confirm fields, units and any difference</p>
                    </div>
                    <ClipboardCheck size={18} />
                  </li>
                  <li>
                    <span className="guide-number">03</span>
                    <div>
                      <strong>Export a packet</strong>
                      <p>Approve the review and keep its sources</p>
                    </div>
                    <ArrowDownToLine size={18} />
                  </li>
                </ol>
              </section>
              <div className="page-heading">
                <div>
                  <span className="eyebrow">YOUR DELIVERY CASES</span>
                  <h1>
                    Investigations
                    <span className="heading-count">
                      {cases.length.toString().padStart(2, "0")}
                    </span>
                  </h1>
                  <p>Open a case to review its documents and quantities.</p>
                </div>
                <button
                  className="btn primary"
                  onClick={() => setModal("create")}
                >
                  <Plus size={16} />
                  New investigation
                </button>
              </div>
              <div className="desk-summary">
                <span>
                  <span className="status-dot amber-text" />
                  {pending} awaiting field review
                </span>
                <span>{published} approved packaging mappings</span>
              </div>
              <section
                className={`panel case-panel ${caseView === "cards" ? "card-view" : ""}`}
              >
                <div className="panel-toolbar">
                  <div className="segmented">
                    <button
                      className={filter === "all" ? "chosen" : ""}
                      onClick={() => setFilter("all")}
                    >
                      All investigations <small>{cases.length}</small>
                    </button>
                    <button
                      className={filter === "needs_review" ? "chosen" : ""}
                      onClick={() => setFilter("needs_review")}
                    >
                      Needs review
                    </button>
                    <button
                      className={filter === "approved" ? "chosen" : ""}
                      onClick={() => setFilter("approved")}
                    >
                      Approved
                    </button>
                  </div>
                  <div className="search">
                    <Search size={16} />
                    <input
                      aria-label="Search investigations"
                      placeholder="Search reference, shipment, supplier…"
                      value={query}
                      onChange={(e) => setQuery(e.target.value)}
                    />
                  </div>
                  <div
                    className="view-switch"
                    aria-label="Investigation layout"
                  >
                    <button
                      aria-label="Card view"
                      aria-pressed={caseView === "cards"}
                      onClick={() => setCaseView("cards")}
                    >
                      <LayoutGrid size={16} />
                    </button>
                    <button
                      aria-label="Table view"
                      aria-pressed={caseView === "table"}
                      onClick={() => setCaseView("table")}
                    >
                      <List size={17} />
                    </button>
                  </div>
                </div>
                {caseView === "cards" ? (
                  <div className="investigation-grid">
                    {filtered.map((c) => (
                      <button
                        className="investigation-card"
                        key={c.id}
                        onClick={() => openCase(c.id)}
                        aria-label={`${c.reference}: ${c.title}`}
                      >
                        <div className="investigation-card-top">
                          <span className="case-ordinal">
                            {c.reference.slice(-2)}
                          </span>
                          <span className="mono">{c.reference}</span>
                          <ArrowUpRight size={18} />
                        </div>
                        <div className="investigation-card-body">
                          <h3>{c.title}</h3>
                          <p>
                            {c.fields.scope.destination}
                            <br />
                            <span className="mono">
                              {c.fields.scope.shipment_ref}
                            </span>
                          </p>
                          <div className="case-quantities">
                            <div>
                              <span>Sent</span>
                              <strong>
                                {quantityLabel(
                                  c.fields.dispatched,
                                  c.fields.dispatch_unit,
                                )}
                              </strong>
                            </div>
                            <ArrowRight size={14} />
                            <div>
                              <span>Receipt</span>
                              <strong>
                                {c.fields.receipts.length === 1
                                  ? quantityLabel(
                                      c.fields.receipts[0].quantity,
                                      c.fields.receipts[0].unit,
                                    )
                                  : `${c.fields.receipts.length} events`}
                              </strong>
                            </div>
                          </div>
                          <span className="candidate-note">
                            {c.fields.fields_reviewed &&
                            c.fields.receipts.every((r) => r.reviewed)
                              ? "Source-linked reviewed values"
                              : "Recorded values · needs field review"}
                          </span>
                        </div>
                        <div className="investigation-card-bottom">
                          <CaseStatus value={c} />
                          <span className="evidence-count">
                            <FileText size={13} />
                            {c.source_count} docs
                          </span>
                        </div>
                      </button>
                    ))}
                  </div>
                ) : (
                  <div className="table-scroll">
                    <table className="case-table">
                      <thead>
                        <tr>
                          <th>INVESTIGATION</th>
                          <th>SHIPMENT / SUPPLIER</th>
                          <th>EVIDENCE</th>
                          <th>STATUS</th>
                          <th>REVISION</th>
                          <th />
                        </tr>
                      </thead>
                      <tbody>
                        {filtered.map((c) => (
                          <tr key={c.id} onClick={() => openCase(c.id)}>
                            <td>
                              <button
                                className="case-name"
                                onClick={(e) => {
                                  e.stopPropagation();
                                  openCase(c.id);
                                }}
                              >
                                <span className="file-tile">
                                  <Files size={20} />
                                </span>
                                <span>
                                  <span className="mono reference">
                                    {c.reference}
                                  </span>
                                  <strong>{c.title}</strong>
                                </span>
                              </button>
                            </td>
                            <td>
                              <span className="mono">
                                {c.fields.scope.shipment_ref}
                              </span>
                              <small>
                                {c.fields.scope.supplier_id}{" "}
                                <span className="dot-separator">·</span>{" "}
                                {c.fields.scope.destination}
                              </small>
                            </td>
                            <td>
                              <span className="evidence-count">
                                <FileText size={15} />
                                {c.source_count} documents
                              </span>
                              <small>
                                {c.fields.scope.item_id} · packaging{" "}
                                {c.fields.scope.packaging_version}
                              </small>
                            </td>
                            <td>
                              <CaseStatus value={c} />
                            </td>
                            <td className="mono muted">
                              r{c.revision.toString().padStart(2, "0")}
                            </td>
                            <td>
                              <ArrowUpRight size={17} className="muted" />
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
                {!filtered.length && (
                  <Empty
                    title="No investigations here yet"
                    detail="Create an investigation or adjust your search."
                  />
                )}
                <div className="table-footer">
                  <span>
                    {filtered.length} investigation
                    {filtered.length !== 1 ? "s" : ""}
                  </span>
                  <span>
                    <ShieldCheck size={13} /> Your workspace, your evidence
                  </span>
                </div>
              </section>
              <div className="mapping-note">
                <BookOpen size={18} />
                <p>
                  Approved packaging mappings help compare cases, cartons and
                  individual items.
                </p>
                <button
                  className="text-btn"
                  onClick={() => setNav("knowledge")}
                >
                  View shared knowledge <ArrowRight size={14} />
                </button>
              </div>
              <div className="footnote">
                <span>QUANTITIES ARE RECORDS. CONCLUSIONS NEED EVIDENCE.</span>
                <span>Asia/Qatar · QAR</span>
              </div>
            </>
          )}

          {nav === "cases" && current && (
            <>
              <button className="back-link" onClick={() => setCurrent(null)}>
                <ArrowLeft size={14} />
                All investigations
              </button>
              <div className="page-heading case-heading">
                <div>
                  <div className="case-kicker">
                    <span className="mono">{current.reference}</span>
                    <span>/</span>
                    <CaseStatus value={current} />
                    <span className="mono muted">
                      REV {current.revision.toString().padStart(2, "0")}
                    </span>
                  </div>
                  <h1>{current.title}</h1>
                  <p>
                    <span className="mono">
                      {current.fields.scope.shipment_ref}
                    </span>
                    <span className="dot-separator">·</span>
                    {current.fields.scope.destination}
                    <span className="dot-separator">·</span>
                    {current.fields.scope.delivery_date}
                  </p>
                </div>
                <div className="actions">
                  {current.sources.length > 0 && (
                    <button className="btn" onClick={() => setModal("upload")}>
                      <Upload size={15} />
                      Add evidence
                    </button>
                  )}
                  <button
                    className="btn primary"
                    disabled={busy}
                    onClick={() =>
                      !current.sources.length
                        ? setModal("upload")
                        : needsFieldReview
                          ? setModal("edit")
                          : reconcile()
                    }
                  >
                    {busy ? (
                      <LoaderCircle size={15} className="spin" />
                    ) : (
                      <GitBranch size={15} />
                    )}
                    {!current.sources.length
                      ? "Add documents"
                      : needsFieldReview
                        ? "Review evidence"
                        : "Compare quantities"}
                  </button>
                </div>
              </div>
              <div className="next-action">
                <Info size={15} />
                <span>
                  {!current.sources.length
                    ? "Start by adding a dispatch CSV and a supported delivery receipt PDF."
                    : needsFieldReview
                      ? "Next: check the extracted quantities and shipment links against the original documents."
                      : current.approval
                        ? "This packet revision is approved. Open Export packet to download it."
                        : current.result?.status === "insufficient_evidence"
                          ? "Some evidence is still missing. Review the findings before drawing a quantity conclusion."
                          : current.result
                            ? "Comparison saved. Review the findings, then approve and export the packet."
                            : "Fields confirmed. Compare quantities to check for differences or missing evidence."}
                </span>
              </div>
              <div className="case-context">
                <span>
                  <Package size={15} />
                  {current.fields.scope.supplier_id}
                </span>
                <span>
                  Item{" "}
                  <strong className="mono">
                    {current.fields.scope.item_id}
                  </strong>
                </span>
                <span>
                  Packaging{" "}
                  <strong>{current.fields.scope.packaging_version}</strong>
                </span>
                <span>
                  <ShieldCheck size={14} />
                  {readable(current.authority)}
                </span>
                <span className="context-mode">
                  {session.context_mode === "fixture"
                    ? "Fixture memory · no live calls"
                    : session.context_mode + " memory"}
                </span>
              </div>
              <div className="tabs">
                {["Evidence", "Reconciliation", "Packet", "Activity"].map(
                  (t) => (
                    <button
                      key={t}
                      className={tab === t ? "active" : ""}
                      onClick={() => setTab(t)}
                    >
                      {tabLabels[t]}
                      {t === "Evidence" && (
                        <small>{current.sources.length}</small>
                      )}
                      {t === "Reconciliation" && current.result && (
                        <span
                          className={`tab-dot ${current.result.status === "resolved" ? "teal-dot" : ""}`}
                        />
                      )}
                    </button>
                  ),
                )}
              </div>
              {tab === "Evidence" && (
                <div className="review-grid">
                  <section className="panel source-panel">
                    <div className="panel-title">
                      <div>
                        <FileText size={16} />
                        <strong>Source evidence</strong>
                      </div>
                      <span className="tiny">PRIVATE ORIGINALS</span>
                    </div>
                    <div className="document-tabs">
                      {current.sources.map((d, i) => (
                        <button
                          key={d.id}
                          className={selected === d.id ? "active" : ""}
                          onClick={() => {
                            setSelected(d.id);
                            setAnchor("");
                            setOriginal(false);
                          }}
                          title={d.filename}
                        >
                          <span className="mono">
                            {(i + 1).toString().padStart(2, "0")}
                          </span>
                          {d.kind === "dispatch"
                            ? "Dispatch"
                            : d.kind === "receipt"
                              ? "Receipt"
                              : d.kind === "specification"
                                ? "Specification"
                                : d.kind === "pending"
                                  ? "Processing"
                                  : d.kind}
                        </button>
                      ))}
                    </div>
                    {doc ? (
                      <>
                        <div className="source-toolbar">
                          <span>
                            <FileText size={14} />
                            {doc.filename}
                          </span>
                          <a
                            className="icon-btn"
                            href={`/api/sources/${doc.id}/file`}
                            target="_blank"
                            rel="noreferrer"
                            title="Open original file"
                          >
                            <ExternalLink size={15} />
                          </a>
                        </div>
                        {doc.warning && (
                          <div className="inline-warning">
                            <AlertTriangle size={15} />
                            {doc.warning}
                          </div>
                        )}
                        {doc.state === "failed" ? (
                          <div className="inline-warning">{doc.error}</div>
                        ) : doc.state !== "succeeded" ? (
                          <div className="processing">
                            <LoaderCircle className="spin" />
                            <h3>Extraction {doc.state}</h3>
                            <p>
                              The worker’s saved job state will appear here.
                            </p>
                          </div>
                        ) : (
                          <div className="document-view">
                            <div className="document-mode">
                              <button
                                className={!original ? "chosen" : ""}
                                onClick={() => setOriginal(false)}
                              >
                                Extracted text
                              </button>
                              <button
                                className={original ? "chosen" : ""}
                                onClick={() => setOriginal(true)}
                              >
                                Original file
                              </button>
                            </div>
                            {original ? (
                              <iframe
                                className="original-frame"
                                src={`/api/sources/${doc.id}/file`}
                                title="Private original document"
                              />
                            ) : (
                              <div className="paper">
                                <div className="paper-brand">
                                  <span className="supplier-square">S</span>
                                  <div>
                                    <strong>SANDSTONE</strong>
                                    <small>SUPPLY CO. / FICTIONAL DEMO</small>
                                  </div>
                                </div>
                                <div className="paper-rule" />
                                <div className="paper-kicker">
                                  {doc.kind === "dispatch"
                                    ? "DISPATCH RECORD"
                                    : doc.kind === "receipt"
                                      ? "DELIVERY RECEIPT"
                                      : doc.kind === "specification"
                                        ? "PACKAGING SPECIFICATION"
                                        : "SUPPORTING ATTACHMENT"}
                                </div>
                                {doc.mime.startsWith("image/") ? (
                                  <img
                                    className="attachment-image"
                                    src={`/api/sources/${doc.id}/file`}
                                    alt="Uploaded supporting evidence; quantities are not inferred"
                                  />
                                ) : (
                                  <pre className="source-text">
                                    {doc.text.split("\n").map((line, i) => (
                                      <span
                                        key={i}
                                        className={
                                          anchor && line.includes(anchor)
                                            ? "highlight"
                                            : ""
                                        }
                                      >
                                        {line || " "}
                                        <br />
                                      </span>
                                    ))}
                                  </pre>
                                )}
                                <div className="paper-bottom">
                                  Exact extracted content above. Review against
                                  the original.
                                  <br />
                                  DIGEST ESTABLISHES BYTE CONSISTENCY, NOT
                                  DELIVERY TRUTH.
                                </div>
                              </div>
                            )}
                          </div>
                        )}
                        <div className="source-footer">
                          <span className="mono">VERSION 1</span>
                          <span className="mono">
                            SHA-256 {doc.digest.slice(0, 16)}…
                          </span>
                        </div>
                      </>
                    ) : (
                      <Empty
                        title="The paper trail starts here"
                        detail="Add a dispatch CSV and a supported receipt PDF."
                      />
                    )}
                  </section>
                  <div className="review-side">
                    <section className="panel">
                      <div className="panel-title">
                        <div>
                          <ClipboardCheck size={17} />
                          <strong>Reviewed quantities</strong>
                        </div>
                        <button
                          className="text-btn"
                          onClick={() => setModal("edit")}
                        >
                          Review & edit <ArrowUpRight size={14} />
                        </button>
                      </div>
                      <div className="quantity-block">
                        <span className="tiny muted">DISPATCHED</span>
                        <div className="big-quantity">
                          {current.fields.dispatched ?? "—"}
                          <small>{current.fields.dispatch_unit}</small>
                          <button
                            title="Show dispatch source"
                            className="source-ref"
                            onClick={() =>
                              setSelected(current.fields.dispatch_source_id)
                            }
                          >
                            01 <ArrowUpRight size={11} />
                          </button>
                        </div>
                        <span className="field-state">
                          {current.fields.fields_reviewed ? (
                            <>
                              <Check size={13} />
                              Fields confirmed by a reviewer
                            </>
                          ) : (
                            <>
                              <Clock3 size={13} />
                              Extracted candidate · needs review
                            </>
                          )}
                        </span>
                      </div>
                      <div className="receipt-list">
                        <span className="tiny muted">
                          PHYSICAL RECEIPT EVENTS
                        </span>
                        {current.fields.receipts.length ? (
                          current.fields.receipts.map((r, i) => (
                            <div className="receipt-row" key={r.event_id}>
                              <span className="receipt-icon">
                                <Package size={17} />
                              </span>
                              <div>
                                <strong>
                                  {r.quantity ?? "Unknown"}{" "}
                                  <span>{r.unit}</span>
                                </strong>
                                <small className="mono">{r.event_id}</small>
                              </div>
                              <button
                                className="source-ref"
                                onClick={() => setSelected(r.source_id)}
                              >
                                {String(
                                  current.sources.findIndex(
                                    (d) => d.id === r.source_id,
                                  ) + 1,
                                ).padStart(2, "0")}{" "}
                                <ArrowUpRight size={11} />
                              </button>
                              <span
                                className={
                                  r.reviewed
                                    ? "check-circle"
                                    : "unchecked-circle"
                                }
                              >
                                {r.reviewed ? (
                                  <Check size={11} />
                                ) : (
                                  <Clock3 size={11} />
                                )}
                              </span>
                            </div>
                          ))
                        ) : (
                          <p className="muted small">
                            No receipt events linked.
                          </p>
                        )}
                      </div>
                      <div className="review-action">
                        <button
                          className="btn full"
                          onClick={() => setModal("edit")}
                        >
                          <ClipboardCheck size={15} />
                          {current.fields.fields_reviewed
                            ? "Edit reviewed fields"
                            : "Confirm fields & shipment links"}
                        </button>
                      </div>
                    </section>
                    <section className="panel context-card">
                      <div className="panel-title">
                        <div>
                          <BookOpen size={17} />
                          <strong>What do we know?</strong>
                        </div>
                      </div>
                      {current.result ? (
                        <>
                          <div
                            className={`finding-overview ${current.result.status === "resolved" ? "good" : ""}`}
                          >
                            <span className="finding-symbol">
                              {current.result.status === "resolved" ? (
                                <Check size={18} />
                              ) : (
                                <AlertTriangle size={18} />
                              )}
                            </span>
                            <div>
                              <strong>
                                {current.result.status === "resolved"
                                  ? "Comparable quantities"
                                  : "A prerequisite is missing"}
                              </strong>
                              <p>
                                {current.result.status === "resolved"
                                  ? `${current.result.dispatched} − ${current.result.received} = ${current.result.difference} ${current.result.base_unit}`
                                  : current.result.unresolved[0]}
                              </p>
                            </div>
                          </div>
                          <button
                            className="text-btn card-link"
                            onClick={() => setTab("Reconciliation")}
                          >
                            View quantity findings <ArrowRight size={14} />
                          </button>
                        </>
                      ) : (
                        <div className="context-body">
                          <span className="mini-eyebrow">
                            BEFORE YOU COMPARE
                          </span>
                          <h3>
                            {current.fields.receipts.some(
                              (r) => r.unit !== current.fields.dispatch_unit,
                            )
                              ? "Can these units be compared?"
                              : "Do these receipts add up?"}
                          </h3>
                          <p>
                            {current.fields.receipts.some(
                              (r) => r.unit !== current.fields.dispatch_unit,
                            )
                              ? "Different units need an approved packaging mapping for this supplier, item and date. Confirm the source fields first."
                              : "Confirm each receipt is a separate physical delivery event. Re-uploading the same document will not add another receipt."}
                          </p>
                          <button
                            className="text-btn"
                            onClick={() =>
                              needsFieldReview ? setModal("edit") : reconcile()
                            }
                          >
                            {needsFieldReview
                              ? "Review fields first"
                              : "Compare these quantities"}{" "}
                            <ArrowRight size={14} />
                          </button>
                        </div>
                      )}
                    </section>
                    {doc && doc.anchors.length > 0 && (
                      <section className="panel anchors">
                        <div className="panel-title">
                          <div>
                            <FileCheck2 size={16} />
                            <strong>Source anchors</strong>
                          </div>
                          <span className="tiny">
                            {doc.anchors.length} TOKENS
                          </span>
                        </div>
                        <div className="anchor-list">
                          {doc.anchors.slice(0, 10).map((a, i) => (
                            <button
                              key={i}
                              onClick={() => {
                                setAnchor(a.quote);
                                setOriginal(false);
                              }}
                              className={anchor === a.quote ? "selected" : ""}
                            >
                              <span>{a.anchor}</span>
                              <strong>{a.quote || "(empty / unknown)"}</strong>
                            </button>
                          ))}
                        </div>
                      </section>
                    )}
                  </div>
                </div>
              )}

              {tab === "Reconciliation" &&
                (current.result ? (
                  <>
                    <div
                      className={`result-banner ${current.result.status === "resolved" ? "resolved" : ""}`}
                    >
                      <span className="result-icon">
                        {current.result.status === "resolved" ? (
                          <CheckCheck size={26} />
                        ) : (
                          <AlertTriangle size={24} />
                        )}
                      </span>
                      <div>
                        <span className="eyebrow">
                          DETERMINISTIC RESULT · QUANTITY/1.0
                        </span>
                        <h2>
                          {current.result.status === "resolved"
                            ? current.result.findings.some(
                                (f) => f.type === "balanced",
                              )
                              ? "No recorded quantity difference"
                              : "Recorded quantity difference"
                            : "Insufficient evidence to compare"}
                        </h2>
                        <p>
                          {current.result.status === "resolved"
                            ? "Comparable reviewed records support this calculation. The result does not determine liability."
                            : "A supported unresolved state. Confirm the missing evidence before drawing a quantity conclusion."}
                        </p>
                      </div>
                    </div>
                    <div className="reconciliation-columns">
                      <section className="panel">
                        <div className="panel-title">
                          <div>
                            <GitBranch size={17} />
                            <strong>Comparison record</strong>
                          </div>
                          <span className="mono tiny">r{current.revision}</span>
                        </div>
                        <div className="calculation">
                          <div>
                            <small>DISPATCHED</small>
                            <strong>{current.result.dispatched ?? "—"}</strong>
                          </div>
                          <span>−</span>
                          <div>
                            <small>PHYSICALLY RECEIVED</small>
                            <strong>{current.result.received ?? "—"}</strong>
                          </div>
                          <span>=</span>
                          <div>
                            <small>RECORDED DIFFERENCE</small>
                            <strong>{current.result.difference ?? "?"}</strong>
                          </div>
                        </div>
                        <p className="calculation-caption">
                          Base unit: {current.result.base_unit} · Missing stays
                          unknown. Rejected subsets are not added twice.
                        </p>
                        <div className="finding-list">
                          {current.result.findings.map((f) => (
                            <article key={f.id}>
                              <span className="mono finding-id">{f.id}</span>
                              <div>
                                <h4>{readable(f.type)}</h4>
                                <p>{f.summary}</p>
                                <div className="inline-sources">
                                  {f.source_ids.map((id, i) => (
                                    <button
                                      key={`${id}-${i}`}
                                      onClick={() => {
                                        setTab("Evidence");
                                        setSelected(id);
                                      }}
                                    >
                                      <FileText size={12} />
                                      {current.sources.find((x) => x.id === id)
                                        ?.filename || id.slice(0, 8)}
                                      <ArrowUpRight size={10} />
                                    </button>
                                  ))}
                                </div>
                              </div>
                            </article>
                          ))}
                        </div>
                      </section>
                      <div>
                        <section className="panel">
                          <div className="panel-title">
                            <div>
                              <BookOpen size={17} />
                              <strong>Knowledge actually used</strong>
                            </div>
                          </div>
                          {current.result.memories.length ? (
                            current.result.memories.map((f) => (
                              <div className="used-memory" key={f.fact_id}>
                                <div className="mini-eyebrow teal-text">
                                  {f.context_origin === "fixture"
                                    ? "PERSISTENT FIXTURE RECALL"
                                    : f.context_origin === "live"
                                      ? "RETRIEVED THROUGH MEKO"
                                      : "MANUALLY APPROVED LOCAL FACT"}
                                </div>
                                <h3>
                                  1 {f.from_unit} = {f.factor} {f.to_unit}
                                </h3>
                                <p>
                                  {f.supplier_id} / {f.item_id} /{" "}
                                  {f.packaging_version}
                                </p>
                                <div className="memory-details">
                                  <span>Source</span>
                                  <strong>{f.source_anchor}</strong>
                                  <span>Approved by</span>
                                  <strong>{f.approved_by}</strong>
                                  <span>Valid</span>
                                  <strong>
                                    {f.valid_from} →{" "}
                                    {f.valid_until || "open end"}
                                  </strong>
                                </div>
                                <span className="mono tiny muted">
                                  {f.fact_id}
                                </span>
                              </div>
                            ))
                          ) : (
                            <div className="context-body">
                              <p>
                                No approved memory was used. Unknown conversions
                                remain unresolved.
                              </p>
                              <button
                                className="btn full"
                                onClick={() => setModal("fact")}
                              >
                                <Plus size={14} />
                                Propose a conversion
                              </button>
                            </div>
                          )}
                          <div className="mode-strip">
                            {current.result.context_state} ·{" "}
                            {current.result.used_fact_ids.length} facts used
                          </div>
                        </section>
                        {current.result.rejected_memories.length > 0 && (
                          <section className="panel rejected-card">
                            <div className="panel-title">
                              <div>
                                <ShieldCheck size={17} />
                                <strong>Memory excluded</strong>
                              </div>
                            </div>
                            {current.result.rejected_memories.map((m, i) => (
                              <div key={i}>
                                <strong>{m.reason}</strong>
                                <small className="mono">{m.fact_id}</small>
                              </div>
                            ))}
                          </section>
                        )}
                        <section className="panel agent-card">
                          <div className="panel-title">
                            <div>
                              <Layers3 size={17} />
                              <strong>Bounded agent roles</strong>
                            </div>
                          </div>
                          {current.result.agents.map((a, i) => (
                            <div className="agent-stage" key={a.role}>
                              <span className="step-number">0{i + 1}</span>
                              <div>
                                <strong>
                                  {a.role[0].toUpperCase() + a.role.slice(1)}
                                </strong>
                                <small>
                                  {a.status === "succeeded"
                                    ? `${a.usage?.mode} · validated output`
                                    : a.status}
                                </small>
                              </div>
                              <span
                                className={
                                  a.status === "succeeded"
                                    ? "teal-text"
                                    : "amber-text"
                                }
                              >
                                {a.status === "succeeded" ? (
                                  <Check size={15} />
                                ) : (
                                  <AlertTriangle size={15} />
                                )}
                              </span>
                            </div>
                          ))}
                          <div className="mode-strip mono">
                            Session {current.result.session_id.slice(0, 12)}…
                          </div>
                        </section>
                      </div>
                    </div>
                  </>
                ) : (
                  <Empty
                    title="Ready when the evidence is"
                    detail="Review the extracted fields, then run reconciliation. Unknown units will remain unresolved."
                  />
                ))}

              {tab === "Packet" && (
                <div className="packet-grid">
                  <section className="panel packet-preview">
                    <div className="panel-title">
                      <div>
                        <FileText size={17} />
                        <strong>Evidence packet</strong>
                      </div>
                      <span className="tiny">REVISION {current.revision}</span>
                    </div>
                    <div className="packet-page">
                      <span className="eyebrow">
                        DELIVERY MEMORY / REVIEW PACKET
                      </span>
                      <h2>{current.title}</h2>
                      <p className="mono">
                        {current.reference} ·{" "}
                        {current.fields.scope.shipment_ref} · revision{" "}
                        {current.revision}
                      </p>
                      <div className="paper-rule" />
                      <p>
                        This review records the available delivery evidence. It
                        does not determine fault, certify delivery, or establish
                        compensation.
                      </p>
                      <h3>Shipment record</h3>
                      <dl className="packet-dl">
                        {Object.entries(current.fields.scope).map(([k, v]) => (
                          <div key={k}>
                            <dt>{readable(k)}</dt>
                            <dd>{v}</dd>
                          </div>
                        ))}
                      </dl>
                      <h3>Findings</h3>
                      {current.result ? (
                        current.result.findings.map((f) => (
                          <p key={f.id}>
                            <strong>{f.id}</strong> {f.summary}
                          </p>
                        ))
                      ) : (
                        <p className="muted">
                          Run reconciliation to prepare findings.
                        </p>
                      )}
                      <h3>Document index</h3>
                      {current.sources.map((d, i) => (
                        <p key={d.id}>
                          <span className="mono">
                            {String(i + 1).padStart(2, "0")}
                          </span>{" "}
                          {d.filename}{" "}
                          <span className="muted">/ v1 / {d.kind}</span>
                        </p>
                      ))}
                      <h3>Unresolved facts</h3>
                      {current.result?.unresolved.length ? (
                        current.result.unresolved.map((u, i) => (
                          <p key={i}>{u}</p>
                        ))
                      ) : (
                        <p>
                          {current.result
                            ? "No unresolved comparison prerequisites."
                            : "Not yet reconciled."}
                        </p>
                      )}
                      <div className="packet-watermark">
                        {current.approval
                          ? "APPROVED SNAPSHOT AVAILABLE"
                          : "DRAFT · HUMAN APPROVAL REQUIRED"}
                      </div>
                    </div>
                  </section>
                  <div>
                    <section className="panel approval-card">
                      <div className="panel-title">
                        <div>
                          <ShieldCheck size={17} />
                          <strong>Human approval</strong>
                        </div>
                      </div>
                      <div className="context-body">
                        <h3>Approve the exact revision.</h3>
                        <p>
                          New evidence or field corrections invalidate approval
                          for future exports. Earlier snapshots stay unchanged.
                        </p>
                        <label className="check-label">
                          <input
                            type="checkbox"
                            checked={ack}
                            onChange={(e) => setAck(e.target.checked)}
                          />
                          <span>
                            I acknowledge the unresolved facts listed in this
                            packet.
                          </span>
                        </label>
                        {session.user.role !== "approver" && (
                          <p className="inline-warning">
                            Switch to the approver demo role to approve.
                          </p>
                        )}
                        <button
                          className="btn primary full"
                          disabled={
                            busy ||
                            session.user.role !== "approver" ||
                            !current.result ||
                            !!current.approval
                          }
                          onClick={approvePacket}
                        >
                          <CheckCheck size={16} />
                          {current.approval
                            ? "Revision approved"
                            : "Approve revision " + current.revision}
                        </button>
                      </div>
                    </section>
                    <section className="panel export-card">
                      <div className="panel-title">
                        <div>
                          <ArrowDownToLine size={17} />
                          <strong>Immutable exports</strong>
                        </div>
                      </div>
                      <div className="context-body">
                        {current.snapshots.length ? (
                          current.snapshots.map((snapshot) => (
                            <div className="snapshot" key={snapshot.id}>
                              <div>
                                <strong>
                                  Approved revision {snapshot.revision}
                                </strong>
                                <span className="small muted">
                                  {new Date(snapshot.created_at).toLocaleString(
                                    "en-GB",
                                    { timeZone: session.timezone },
                                  )}
                                </span>
                              </div>
                              <div className="actions">
                                <a
                                  className="btn"
                                  href={`/api/snapshots/${snapshot.id}/export/pdf`}
                                >
                                  <ArrowDownToLine size={13} />
                                  PDF
                                </a>
                                <a
                                  className="btn"
                                  href={`/api/snapshots/${snapshot.id}/export/json`}
                                >
                                  <ArrowDownToLine size={13} />
                                  JSON
                                </a>
                              </div>
                            </div>
                          ))
                        ) : (
                          <p>
                            Approve a revision to generate a source-linked PDF
                            and JSON packet from the same saved snapshot.
                          </p>
                        )}
                      </div>
                    </section>
                  </div>
                </div>
              )}
              {tab === "Activity" && (
                <section className="panel activity-panel">
                  <div className="panel-title">
                    <div>
                      <History size={17} />
                      <strong>Observable operations</strong>
                    </div>
                    <span className="tiny">FACTUAL SUMMARIES ONLY</span>
                  </div>
                  {activity.map((e, i) => (
                    <article className="activity-row" key={String(e.id)}>
                      <div className="timeline-dot" />
                      <div>
                        <span className="mini-eyebrow">
                          {String(e.actor)} · {readable(String(e.operation))}
                        </span>
                        <h4>{String(e.summary)}</h4>
                        <div className="activity-meta">
                          <span>
                            {new Date(String(e.at)).toLocaleString("en-GB", {
                              timeZone: session.timezone,
                            })}
                          </span>
                          {e.revision != null && (
                            <span>revision {String(e.revision)}</span>
                          )}
                          {Array.isArray(e.fact_ids) &&
                            e.fact_ids.length > 0 && (
                              <span>
                                {e.fact_ids.length} approved fact references
                              </span>
                            )}
                        </div>
                      </div>
                    </article>
                  ))}
                  {!activity.length && (
                    <Empty
                      title="A clear history starts here"
                      detail="Uploads, human corrections, approvals and runtime operations appear as they occur."
                    />
                  )}
                </section>
              )}
            </>
          )}

          {nav === "knowledge" && (
            <>
              <div className="page-heading">
                <div>
                  <span className="eyebrow">
                    REVIEWED ONCE. REUSED WITHIN SCOPE.
                  </span>
                  <h1>Shared knowledge</h1>
                  <p>
                    Small, explicit facts with a source, a validity range and a
                    human decision.
                  </p>
                </div>
                <button
                  className="btn"
                  onClick={() => action(() => load(current?.id))}
                >
                  <RefreshCw size={15} />
                  Refresh
                </button>
              </div>
              <div className="knowledge-banner">
                <BookOpen size={22} />
                <div>
                  <strong>
                    {session.context_mode === "fixture"
                      ? "Persistent fixture context"
                      : "Governed shared context"}
                  </strong>
                  <p>
                    {session.context_mode === "fixture"
                      ? "These facts demonstrate the approval and reuse workflow locally. They are not live Meko memories."
                      : "Local approval and shared publication are tracked separately."}
                  </p>
                </div>
                <span className="mode-pill">
                  {session.context_mode.toUpperCase()}
                </span>
              </div>
              {facts.length ? (
                <div className="knowledge-grid">
                  {facts.map((f) => (
                    <section className="panel knowledge-fact" key={f.fact_id}>
                      <header>
                        <span className="mini-eyebrow">UNIT CONVERSION</span>
                        <Badge
                          value={f.status}
                          label={
                            f.status === "published" &&
                            f.publication?.mode === "fixture"
                              ? "published · fixture"
                              : undefined
                          }
                        />
                      </header>
                      <h2>
                        1 {f.from_unit} <span>=</span> {f.factor} {f.to_unit}
                      </h2>
                      <p>{f.scope_description}</p>
                      <div className="scope-tags">
                        <span>{f.supplier_id}</span>
                        <span>{f.item_id}</span>
                        <span>{f.packaging_version}</span>
                      </div>
                      <dl>
                        <div>
                          <dt>Valid from</dt>
                          <dd>{f.valid_from}</dd>
                        </div>
                        <div>
                          <dt>Valid until</dt>
                          <dd>{f.valid_until || "Explicit open end"}</dd>
                        </div>
                        <div>
                          <dt>Source anchor</dt>
                          <dd>{f.source_anchor}</dd>
                        </div>
                        <div>
                          <dt>Approved by</dt>
                          <dd>{f.approved_by || "Not approved"}</dd>
                        </div>
                        <div>
                          <dt>Publication</dt>
                          <dd>
                            {f.publication
                              ? `${f.publication.mode} / ${f.publication.id.slice(0, 24)}…`
                              : "Pending human approval or worker publication"}
                          </dd>
                        </div>
                      </dl>
                      {f.status === "candidate" && (
                        <button
                          className="btn primary full"
                          disabled={user?.role !== "approver" || busy}
                          onClick={() => {
                            setModal("approve-fact:" + f.fact_id);
                          }}
                        >
                          <ShieldCheck size={15} />
                          Review & approve sharing
                        </button>
                      )}
                      <footer>
                        <span className="mono">
                          {f.fact_id.slice(0, 12)}… / r{f.canonical_revision}
                        </span>
                        <ShieldCheck size={14} />
                      </footer>
                    </section>
                  ))}
                </div>
              ) : (
                <section className="panel">
                  <Empty
                    title="An approved fact starts with evidence"
                    detail="Open the first investigation, review the fictional supplier specification, and propose a scoped conversion in the reconciliation tab."
                  />
                  <button
                    className="btn empty-action"
                    onClick={() =>
                      openCase(
                        cases.find((c) => c.reference === "DM-0001")?.id ||
                          cases[0]?.id,
                      )
                    }
                  >
                    Open the first case <ArrowRight size={15} />
                  </button>
                </section>
              )}
            </>
          )}

          {nav === "evaluation" && (
            <>
              <div className="page-heading">
                <div>
                  <span className="eyebrow">
                    SHOW THE WORK. MEASURE THE DIFFERENCE.
                  </span>
                  <h1>Demo & evaluation</h1>
                  <p>
                    Four controlled scenarios. Clear boundaries between fixtures
                    and live integration.
                  </p>
                </div>
              </div>
              <div className="demo-scenarios">
                {[
                  {
                    ref: "DM-0001",
                    title: "Learn a packaging fact",
                    desc: "Five cases, 60 eaches. Confirm that the missing conversion remains unknown. Review the supplier specification, then approve a scoped fact.",
                  },
                  {
                    ref: "DM-0002",
                    title: "Carry context into a new session",
                    desc: "A new shipment with the same supplier, item and packaging. Reconcile after publication; inspect the reused fact and source.",
                  },
                  {
                    ref: "DM-0003",
                    title: "Know when memory does not apply",
                    desc: "The same product label from supplier S-02. Reject the first supplier’s conversion and preserve the unresolved state.",
                  },
                  {
                    ref: "DM-0004",
                    title: "Add receipts without adding duplicates",
                    desc: "An 18-carton receipt against 20 dispatched. Import receipt-2.pdf to complete the delivery, then re-upload it to verify deduplication.",
                  },
                ].map((s, i) => (
                  <button
                    className="panel demo-scenario"
                    key={s.ref}
                    onClick={() =>
                      openCase(
                        cases.find((c) => c.reference === s.ref)?.id || "",
                      )
                    }
                  >
                    <span className="scenario-num">0{i + 1}</span>
                    <div>
                      <span className="mono tiny">{s.ref}</span>
                      <h3>{s.title}</h3>
                      <p>{s.desc}</p>
                    </div>
                    <ArrowUpRight size={18} />
                  </button>
                ))}
              </div>
              <section className="panel benchmark">
                <div className="panel-title">
                  <div>
                    <SlidersHorizontal size={17} />
                    <strong>Evaluation boundaries</strong>
                  </div>
                  <Badge value="candidate" label="Live results pending" />
                </div>
                <div className="benchmark-body">
                  <div>
                    <span className="mini-eyebrow">A / STATELESS</span>
                    <h3>Repeat-learning baseline</h3>
                    <p>Exact rules receive no persisted shared conversions.</p>
                  </div>
                  <div>
                    <span className="mini-eyebrow">B / FULL CONTEXT</span>
                    <h3>Approved bundle</h3>
                    <p>
                      The same rules receive the complete approved fixture
                      bundle.
                    </p>
                  </div>
                  <div>
                    <span className="mini-eyebrow">C / MEKO</span>
                    <h3>Scoped remote recall</h3>
                    <p>
                      Requires configured credentials, a demo datapack and a
                      live run. No scores are fabricated.
                    </p>
                  </div>
                </div>
                <div className="mode-strip">
                  CLI fixture rule checks are not a model benchmark. Token
                  savings and total cost have not been measured.
                </div>
              </section>
              <section className="panel fixture-downloads">
                <h3>Original fictional input files</h3>
                <p>Download the supported examples for manual import.</p>
                <div className="actions">
                  {[
                    "dispatch.csv",
                    "receipt-60.pdf",
                    "receipt-2.pdf",
                    "supplier-spec.pdf",
                  ].map((name) => (
                    <a
                      className="btn"
                      key={name}
                      href={`/api/demo/fixtures/${name}`}
                    >
                      <ArrowDownToLine size={14} />
                      {name}
                    </a>
                  ))}
                </div>
              </section>
            </>
          )}

          {nav === "settings" && (
            <>
              <div className="page-heading">
                <div>
                  <span className="eyebrow">WORKSPACE CONFIGURATION</span>
                  <h1>Settings & readiness</h1>
                  <p>
                    Observed state, explicit limits and server-side
                    configuration.
                  </p>
                </div>
              </div>
              <div className="settings-grid">
                <section className="panel">
                  <div className="panel-title">
                    <div>
                      <GitBranch size={17} />
                      <strong>Context integration</strong>
                    </div>
                  </div>
                  <div className="context-body">
                    <Badge
                      value="candidate"
                      label={String(
                        integration?.state || "Checking configuration",
                      )}
                    />
                    <h3>
                      {session.context_mode === "fixture"
                        ? "Fixture context is active"
                        : "Meko context adapter"}
                    </h3>
                    <p>
                      {String(
                        integration?.message || "Loading saved configuration…",
                      )}
                    </p>
                    <dl className="settings-dl">
                      <div>
                        <dt>Context mode</dt>
                        <dd>{session.context_mode}</dd>
                      </div>
                      <div>
                        <dt>Runtime agent mode</dt>
                        <dd>{session.agent_mode}</dd>
                      </div>
                      <div>
                        <dt>Live cross-agent verification</dt>
                        <dd>Not verified</dd>
                      </div>
                      <div>
                        <dt>Credentials</dt>
                        <dd>Server-side .env only</dd>
                      </div>
                    </dl>
                  </div>
                </section>
                <section className="panel">
                  <div className="panel-title">
                    <div>
                      <Settings2 size={17} />
                      <strong>Local workspace</strong>
                    </div>
                  </div>
                  <div className="context-body">
                    <dl className="settings-dl">
                      <div>
                        <dt>Timezone</dt>
                        <dd>{session.timezone}</dd>
                      </div>
                      <div>
                        <dt>Example currency</dt>
                        <dd>{session.currency}</dd>
                      </div>
                      <div>
                        <dt>Uploads</dt>
                        <dd>5 MiB / 10 PDF pages</dd>
                      </div>
                      <div>
                        <dt>Cases / sources</dt>
                        <dd>50 per workspace / 25 per case</dd>
                      </div>
                      <div>
                        <dt>Deployment</dt>
                        <dd>
                          {session.hosted_demo
                            ? "Isolated 24-hour fictional sandbox"
                            : "Loopback-only synthetic demo"}
                        </dd>
                      </div>
                    </dl>
                    <label className="form-field">
                      Demo workspace
                      <select
                        value={
                          session.user.workspace_id.endsWith("-north")
                            ? "demo-north"
                            : "demo-south"
                        }
                        onChange={(e) =>
                          action(async () => {
                            setCurrent(null);
                            await login(session.user!.role, e.target.value);
                          })
                        }
                      >
                        <option value="demo-north">North workspace</option>
                        <option value="demo-south">
                          South workspace (isolation control)
                        </option>
                      </select>
                    </label>
                  </div>
                </section>
              </div>
              <section className="panel jobs-panel">
                <div className="panel-title">
                  <div>
                    <Clock3 size={17} />
                    <strong>Durable processing jobs</strong>
                  </div>
                  <button
                    className="text-btn"
                    onClick={() =>
                      action(async () =>
                        setIntegration(await api("/integration")),
                      )
                    }
                  >
                    Refresh <RefreshCw size={13} />
                  </button>
                </div>
                <div className="table-scroll">
                  <table>
                    <thead>
                      <tr>
                        <th>OPERATION</th>
                        <th>STATE</th>
                        <th>ATTEMPTS</th>
                        <th>DETAIL</th>
                      </tr>
                    </thead>
                    <tbody>
                      {(
                        (integration?.jobs || []) as {
                          id: string;
                          kind: string;
                          status: string;
                          attempts: number;
                          message: string;
                        }[]
                      ).map((j) => (
                        <tr key={j.id}>
                          <td>{readable(j.kind)}</td>
                          <td>
                            <Badge value={j.status} />
                          </td>
                          <td>{j.attempts}</td>
                          <td>{j.message || "—"}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </section>
            </>
          )}
        </main>
        <footer className="app-footer">
          <span>
            <Layers3 size={13} />
            DELIVERY MEMORY
          </span>
          <span>Human review. Exact rules. Context with provenance.</span>
          <span>v0.1 · Local demo</span>
        </footer>
      </div>

      {modal === "edit" && current && (
        <EditModal
          value={current}
          busy={busy}
          close={() => setModal("")}
          save={(fields) =>
            action(async () => {
              const next = await api<Case>(
                `/cases/${current.id}/fields`,
                "PUT",
                {
                  ...fields,
                  revision: current.revision,
                  reason:
                    "Human reviewed source quantities, shipment links and receipt semantics.",
                },
              );
              setCurrent(next);
              await load(next.id);
              setModal("");
              setNotice(
                "Reviewed fields saved. Previous values remain in case activity.",
              );
            })
          }
        />
      )}
      {modal === "create" && (
        <CreateModal
          busy={busy}
          close={() => setModal("")}
          save={(body) =>
            action(async () => {
              const next = await api<Case>("/cases", "POST", body);
              await load(next.id);
              setModal("");
              setTab("Evidence");
              setNav("cases");
            })
          }
        />
      )}
      {modal === "upload" && current && (
        <UploadModal
          busy={busy}
          hosted={session.hosted_demo}
          close={() => setModal("")}
          save={(file) =>
            action(async () => {
              const form = new FormData();
              form.set("file", file);
              const result = await api<{
                duplicate: boolean;
                message?: string;
              }>(`/cases/${current.id}/sources`, "POST", form);
              await load(current.id);
              setModal("");
              setNotice(
                result.duplicate
                  ? result.message || "Duplicate excluded"
                  : "Private source queued. The worker will extract candidates for review.",
              );
            })
          }
        />
      )}
      {modal === "fact" && current && (
        <FactModal
          value={current}
          busy={busy}
          close={() => setModal("")}
          save={(body) =>
            action(async () => {
              await api("/facts", "POST", body);
              await load(current.id);
              setModal("");
              setNav("knowledge");
              setNotice(
                "Candidate saved. An approver must confirm the exact scope and sharing.",
              );
            })
          }
        />
      )}
      {modal.startsWith("approve-fact:") &&
        (() => {
          const f = facts.find((f) => f.fact_id === modal.split(":")[1]);
          return f ? (
            <ApproveFactModal
              fact={f}
              busy={busy}
              close={() => setModal("")}
              save={() =>
                action(async () => {
                  await api(`/facts/${f.fact_id}/approve`, "POST", {
                    revision: f.canonical_revision,
                    share_confirmed: true,
                  });
                  await load(current?.id);
                  setModal("");
                  setNotice(
                    "Approved locally. Publication is queued; refresh to inspect its actual state.",
                  );
                })
              }
            />
          ) : null;
        })()}
    </div>
  );
}

function EditModal({
  value,
  busy,
  close,
  save,
}: {
  value: Case;
  busy: boolean;
  close: () => void;
  save: (f: Fields) => void;
}) {
  const [fields, setFields] = useState<Fields>(structuredClone(value.fields));
  const setScope = (key: string, v: string) =>
    setFields({ ...fields, scope: { ...fields.scope, [key]: v } });
  function updateReceipt(i: number, key: string, v: unknown) {
    setFields({
      ...fields,
      receipts: fields.receipts.map((r, j) =>
        i === j ? { ...r, [key]: v } : r,
      ),
    });
  }
  return (
    <Modal
      title="Review the source fields"
      subtitle="Corrections create a revision. Original extracts remain unchanged."
      close={close}
      wide
    >
      <form
        onSubmit={(e) => {
          e.preventDefault();
          save(fields);
        }}
      >
        <div className="modal-body">
          <div className="inline-info">
            <Info size={17} />
            Confirm identifiers against the originals. A shared PO or similar
            description alone is not a shipment match.
          </div>
          <h3>Shipment identity</h3>
          <div className="form-grid">
            {Object.entries(fields.scope).map(([k, v]) => (
              <label className="form-field" key={k}>
                {readable(k)}
                <input
                  required
                  type={k === "delivery_date" ? "date" : "text"}
                  value={v}
                  onChange={(e) => setScope(k, e.target.value)}
                />
              </label>
            ))}
          </div>
          <h3>Dispatch record</h3>
          <div className="form-grid three">
            <label className="form-field">
              Dispatched quantity
              <input
                placeholder="Unknown"
                value={fields.dispatched ?? ""}
                onChange={(e) =>
                  setFields({ ...fields, dispatched: e.target.value || null })
                }
              />
            </label>
            <label className="form-field">
              Unit
              <select
                value={fields.dispatch_unit}
                onChange={(e) =>
                  setFields({ ...fields, dispatch_unit: e.target.value })
                }
              >
                {units.map((u) => (
                  <option key={u}>{u}</option>
                ))}
              </select>
            </label>
            <label className="form-field">
              Source
              <select
                required
                value={fields.dispatch_source_id}
                onChange={(e) =>
                  setFields({ ...fields, dispatch_source_id: e.target.value })
                }
              >
                <option value="">Select a source</option>
                {value.sources
                  .filter((d) => d.state === "succeeded")
                  .map((d) => (
                    <option value={d.id} key={d.id}>
                      {d.filename}
                    </option>
                  ))}
              </select>
            </label>
          </div>
          <h3>Physical receipt events</h3>
          {fields.receipts.map((r, i) => (
            <div className="receipt-edit" key={i}>
              <div className="form-grid three">
                <label className="form-field">
                  Event ID
                  <input
                    required
                    value={r.event_id}
                    onChange={(e) =>
                      updateReceipt(i, "event_id", e.target.value)
                    }
                  />
                </label>
                <label className="form-field">
                  Physical quantity
                  <input
                    placeholder="Unknown"
                    value={r.quantity ?? ""}
                    onChange={(e) =>
                      updateReceipt(i, "quantity", e.target.value || null)
                    }
                  />
                </label>
                <label className="form-field">
                  Unit
                  <select
                    value={r.unit}
                    onChange={(e) => updateReceipt(i, "unit", e.target.value)}
                  >
                    {units.map((u) => (
                      <option key={u}>{u}</option>
                    ))}
                  </select>
                </label>
                {["shipment_ref", "destination", "item_id"].map((k) => (
                  <label className="form-field" key={k}>
                    {readable(k)}
                    <input
                      required
                      value={String(r[k as keyof typeof r])}
                      onChange={(e) => updateReceipt(i, k, e.target.value)}
                    />
                  </label>
                ))}
                <label className="form-field">
                  Semantics
                  <select
                    value={r.semantics}
                    onChange={(e) =>
                      updateReceipt(i, "semantics", e.target.value)
                    }
                  >
                    <option value="incremental">Incremental event</option>
                    <option value="cumulative">Cumulative total</option>
                    <option value="unknown">Unknown</option>
                  </select>
                </label>
                <label className="form-field">
                  Granularity
                  <select
                    value={r.granularity}
                    onChange={(e) =>
                      updateReceipt(i, "granularity", e.target.value)
                    }
                  >
                    <option value="item">Item / SKU</option>
                    <option value="container">Container only</option>
                  </select>
                </label>
                <label className="form-field">
                  Movement
                  <select
                    value={r.movement}
                    onChange={(e) =>
                      updateReceipt(i, "movement", e.target.value)
                    }
                  >
                    <option value="receipt">Physical receipt</option>
                    <option value="return">Separate return</option>
                  </select>
                </label>
                <label className="form-field">
                  Accepted subset
                  <input
                    placeholder="Unknown"
                    value={r.accepted ?? ""}
                    onChange={(e) =>
                      updateReceipt(i, "accepted", e.target.value || null)
                    }
                  />
                </label>
                <label className="form-field">
                  Rejected subset
                  <input
                    placeholder="Unknown"
                    value={r.rejected ?? ""}
                    onChange={(e) =>
                      updateReceipt(i, "rejected", e.target.value || null)
                    }
                  />
                </label>
              </div>
              <label className="check-label">
                <input
                  type="checkbox"
                  checked={r.reviewed}
                  onChange={(e) =>
                    updateReceipt(i, "reviewed", e.target.checked)
                  }
                />
                <span>
                  I checked this event’s quantity, identity, granularity and
                  semantics.
                </span>
              </label>
            </div>
          ))}
          <label className="check-label">
            <input
              type="checkbox"
              checked={fields.fields_reviewed}
              onChange={(e) =>
                setFields({ ...fields, fields_reviewed: e.target.checked })
              }
            />
            <span>
              I reviewed the shipment link, dispatch quantity and source
              references.
            </span>
          </label>
          <p className="small muted">
            A blank quantity stays unknown. Physical receipt includes any
            rejected subset; do not add rejected units again.
          </p>
        </div>
        <div className="modal-footer">
          <button className="btn" type="button" onClick={close}>
            Cancel
          </button>
          <button className="btn primary" disabled={busy}>
            <Check size={15} />
            Save reviewed revision
          </button>
        </div>
      </form>
    </Modal>
  );
}

function CreateModal({
  busy,
  close,
  save,
}: {
  busy: boolean;
  close: () => void;
  save: (body: unknown) => void;
}) {
  return (
    <Modal
      title="New investigation"
      subtitle="Identify the delivery and your review authority."
      close={close}
    >
      <form
        onSubmit={(e) => {
          e.preventDefault();
          const d = Object.fromEntries(new FormData(e.currentTarget));
          save({
            title: d.title,
            authority: d.authority,
            scope: {
              supplier_id: d.supplier_id,
              item_id: d.item_id,
              packaging_version: d.packaging_version,
              shipment_ref: d.shipment_ref,
              destination: d.destination,
              delivery_date: d.delivery_date,
            },
          });
        }}
      >
        <div className="modal-body">
          <label className="form-field">
            Investigation title
            <input
              name="title"
              required
              minLength={3}
              maxLength={120}
              placeholder="A delivery that needs a closer look"
            />
          </label>
          <div className="form-grid">
            {[
              { k: "shipment_ref", p: "SND-1052" },
              { k: "destination", p: "Doha / Store 04" },
              { k: "supplier_id", p: "S-01" },
              { k: "item_id", p: "P-001" },
              { k: "packaging_version", p: "V2" },
              { k: "delivery_date", p: "" },
            ].map((f) => (
              <label className="form-field" key={f.k}>
                {readable(f.k)}
                <input
                  name={f.k}
                  type={f.k === "delivery_date" ? "date" : "text"}
                  required
                  placeholder={f.p}
                />
              </label>
            ))}
          </div>
          <label className="form-field">
            Your authority
            <select name="authority">
              <option value="operations_reviewer">Operations reviewer</option>
              <option value="authorized_shipper">Authorized shipper</option>
              <option value="evidence_contributor">Evidence contributor</option>
            </select>
          </label>
          <p className="small muted">
            Contributing evidence does not establish authority to file a claim.
          </p>
        </div>
        <div className="modal-footer">
          <button type="button" className="btn" onClick={close}>
            Cancel
          </button>
          <button className="btn primary" disabled={busy}>
            Create investigation <ArrowRight size={15} />
          </button>
        </div>
      </form>
    </Modal>
  );
}

function UploadModal({
  busy,
  hosted = false,
  close,
  save,
}: {
  busy: boolean;
  hosted?: boolean;
  close: () => void;
  save: (file: File) => void;
}) {
  const [file, setFile] = useState<File | null>(null);
  return (
    <Modal
      title="Add source evidence"
      subtitle={
        hosted
          ? "Fictional sample documents only. Your session expires after 24 hours."
          : "Private originals. Candidate extracts. Human review."
      }
      close={close}
    >
      <div className="modal-body">
        {hosted ? (
          <div className="form-field">
            <strong>Choose a fictional sample</strong>
            <p>No real records. Each visitor has a separate demo workspace.</p>
            <select
              aria-label="Sample document"
              defaultValue=""
              onChange={async (e) => {
                const name = e.target.value;
                if (!name) {
                  setFile(null);
                  return;
                }
                const response = await fetch(`/api/demo/fixtures/${name}`);
                if (response.ok)
                  setFile(new File([await response.blob()], name));
              }}
            >
              <option value="">Select a sample document</option>
              {[
                "receipt-2.pdf",
                "receipt-18.pdf",
                "receipt-60.pdf",
                "dispatch.csv",
                "supplier-spec.pdf",
              ].map((name) => (
                <option key={name} value={name}>
                  {name}
                </option>
              ))}
            </select>
          </div>
        ) : (
          <label className="upload-zone">
            <Upload size={28} />
            <strong>{file ? file.name : "Choose a source document"}</strong>
            <span>Dispatch CSV · DM-RECEIPT/1 PDF · PNG/JPEG attachment</span>
            <small>5 MiB maximum · 10 PDF pages · UTF-8 CSV</small>
            <input
              aria-label="Source document"
              type="file"
              accept=".csv,.pdf,.png,.jpg,.jpeg"
              onChange={(e) => setFile(e.target.files?.[0] || null)}
            />
          </label>
        )}
        <div className="import-schema">
          <span className="mini-eyebrow">
            SUPPORTED DISPATCH COLUMNS / FIXED ORDER
          </span>
          <code>
            shipment_ref, destination, delivery_date, supplier_id, item_id,
            packaging_version, dispatched, unit
          </code>
          <p>
            One shipment/item per CSV. Leading zeroes are preserved. Empty
            quantities remain unknown. PDFs must use the supported digital
            template; images are supporting attachments.
          </p>
        </div>
        <div className="inline-info">
          <ShieldCheck size={17} />
          Uploads do not approve fields or authorize a shared memory. Duplicate
          bytes are linked once.
        </div>
      </div>
      <div className="modal-footer">
        <button className="btn" onClick={close}>
          Cancel
        </button>
        <button
          className="btn primary"
          disabled={!file || busy}
          onClick={() => file && save(file)}
        >
          {busy ? (
            <LoaderCircle size={15} className="spin" />
          ) : (
            <Upload size={15} />
          )}
          Queue extraction
        </button>
      </div>
    </Modal>
  );
}

function FactModal({
  value,
  busy,
  close,
  save,
}: {
  value: Case;
  busy: boolean;
  close: () => void;
  save: (body: unknown) => void;
}) {
  const spec =
    value.sources.find((s) => s.kind === "specification") || value.sources[0];
  const [source, setSource] = useState(spec?.version || "");
  const sourceDoc = value.sources.find((s) => s.version === source);
  return (
    <Modal
      title="Propose a scoped conversion"
      subtitle="A candidate is not approved knowledge. Check the source first."
      close={close}
    >
      <form
        onSubmit={(e) => {
          e.preventDefault();
          const d = Object.fromEntries(new FormData(e.currentTarget));
          save({
            case_id: value.id,
            supplier_id: d.supplier_id,
            item_id: d.item_id,
            packaging_version: d.packaging_version,
            from_unit: d.from_unit,
            to_unit: d.to_unit,
            factor: d.factor,
            valid_from: d.valid_from,
            valid_until: d.valid_until || null,
            source_document_version: source,
            source_anchor: d.source_anchor,
            scope_description: d.scope_description,
            supersedes: null,
          });
        }}
      >
        <div className="modal-body">
          <div className="form-grid three">
            {["supplier_id", "item_id", "packaging_version"].map((k) => (
              <label className="form-field" key={k}>
                {readable(k)}
                <input
                  name={k}
                  required
                  defaultValue={
                    value.fields.scope[k as keyof typeof value.fields.scope]
                  }
                />
              </label>
            ))}
          </div>
          <div className="form-grid three">
            <label className="form-field">
              From unit
              <select name="from_unit" defaultValue="case">
                {units.map((u) => (
                  <option key={u}>{u}</option>
                ))}
              </select>
            </label>
            <label className="form-field">
              Each source unit contains
              <input
                name="factor"
                required
                placeholder="Read from the specification"
              />
            </label>
            <label className="form-field">
              To unit
              <select name="to_unit" defaultValue="each">
                {units.map((u) => (
                  <option key={u}>{u}</option>
                ))}
              </select>
            </label>
          </div>
          <div className="form-grid">
            <label className="form-field">
              Valid from
              <input name="valid_from" type="date" required />
            </label>
            <label className="form-field">
              Valid until (blank = open end)
              <input name="valid_until" type="date" />
            </label>
          </div>
          <label className="form-field">
            Source document
            <select value={source} onChange={(e) => setSource(e.target.value)}>
              {value.sources
                .filter((d) => d.state === "succeeded")
                .map((d) => (
                  <option value={d.version} key={d.id}>
                    {d.filename} / version 1
                  </option>
                ))}
            </select>
          </label>
          <label className="form-field">
            Source anchor
            <select name="source_anchor" required>
              {[...new Set(sourceDoc?.anchors.map((a) => a.anchor) || [])].map(
                (a) => (
                  <option key={a}>{a}</option>
                ),
              )}
            </select>
          </label>
          <div className="source-excerpt">{sourceDoc?.text}</div>
          <label className="form-field">
            Scope description
            <textarea
              name="scope_description"
              required
              minLength={5}
              placeholder="Describe exactly where this source-backed mapping applies."
            />
          </label>
        </div>
        <div className="modal-footer">
          <button type="button" className="btn" onClick={close}>
            Cancel
          </button>
          <button className="btn primary" disabled={busy}>
            Save candidate <ArrowRight size={15} />
          </button>
        </div>
      </form>
    </Modal>
  );
}

function ApproveFactModal({
  fact,
  busy,
  close,
  save,
}: {
  fact: Fact;
  busy: boolean;
  close: () => void;
  save: () => void;
}) {
  const [confirmed, setConfirmed] = useState(false);
  return (
    <Modal
      title="Approve and share this fact"
      subtitle="Confirm the exact scope and team visibility."
      close={close}
    >
      <div className="modal-body">
        <div className="approval-formula">
          1 {fact.from_unit} = {fact.factor} {fact.to_unit}
        </div>
        <p>
          <strong>
            {fact.supplier_id} / {fact.item_id} / {fact.packaging_version}
          </strong>
          <br />
          {fact.scope_description}
        </p>
        <p>
          Valid {fact.valid_from} through{" "}
          {fact.valid_until || "an explicit open end"}.<br />
          Source: {fact.source_document_version} / {fact.source_anchor}.
        </p>
        <div className="inline-warning">
          <Info size={18} />
          <span>
            In live mode, promotion moves the candidate out of private memory
            into the datapack’s shared knowledge. Every authorized datapack
            member can retrieve it. Fixture mode persists the same contract
            locally.
          </span>
        </div>
        <label className="check-label">
          <input
            type="checkbox"
            checked={confirmed}
            onChange={(e) => setConfirmed(e.target.checked)}
          />
          <span>
            I verified the source and scope, and approve team visibility and
            promotion.
          </span>
        </label>
      </div>
      <div className="modal-footer">
        <button className="btn" onClick={close}>
          Cancel
        </button>
        <button
          className="btn primary"
          disabled={!confirmed || busy}
          onClick={save}
        >
          <ShieldCheck size={15} />
          Approve & queue publication
        </button>
      </div>
    </Modal>
  );
}
