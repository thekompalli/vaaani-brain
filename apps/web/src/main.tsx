import React, { useEffect, useMemo, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  Activity,
  Archive,
  Brain,
  Check,
  ChevronRight,
  CircleAlert,
  Clock3,
  Database,
  Diamond,
  FileText,
  GitFork,
  Hexagon,
  Inbox,
  Layers3,
  Link,
  Loader2,
  Lock,
  Mic,
  Network,
  Paperclip,
  Plus,
  Radio,
  RefreshCw,
  Search,
  Send,
  ShieldCheck,
  Square,
  UploadCloud,
  UserRound,
  X,
} from "lucide-react";
import "./styles.css";

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

type Space = {
  id: string;
  name: string;
  description?: string;
};

type Thread = {
  id: string;
  space_id: string;
  type: string;
  name: string;
  description?: string;
  archived: boolean;
};

type Capsule = {
  id: string;
  space_id: string;
  home_thread_id: string;
  title: string;
  source_type: string;
  source_app?: string;
  raw_text?: string;
  normalized_text?: string;
  participants: string[];
  linked_thread_ids: string[];
  entity_mentions: Array<{ name: string; entity_id: string; type: string }>;
  metadata: Record<string, unknown>;
  privacy_level: string;
  allow_in_vaaani: boolean;
  pack_eligible: boolean;
  realtime_eligible: boolean;
  routing_status: string;
  processing_status: string;
  approval_state: string;
  captured_at: string;
};

type ReviewItem = {
  id: string;
  space_id: string;
  capsule_id?: string;
  item_type: string;
  title: string;
  body: string;
  payload: Record<string, unknown>;
  impact_level: string;
  status: string;
  created_at: string;
};

type Fact = {
  id: string;
  predicate: string;
  object_value: string;
  fact_type: string;
  confidence: number;
  impact_level: string;
  current_status: string;
  source_capsule_id?: string;
};

type Commitment = {
  id: string;
  description: string;
  status: string;
  review_status: string;
  confidence: number;
  source_capsule_id?: string;
};

type GraphResponse = {
  nodes: Array<{ id: string; label: string; type: string }>;
  edges: Array<{ id: string; from_id: string; to_id: string; edge_type: string; strength: number; confidence: number }>;
};

type AskResponse = {
  answer: string;
  sources: Array<{ capsule_id: string; chunk_id?: string; title: string; excerpt: string; score: number }>;
  graph_context: string[];
  retrieval_status: Record<string, unknown>;
};

type PackDraft = {
  id: string;
  title: string;
  selected_capsule_ids: string[];
  selected_fact_ids: string[];
  selected_commitment_ids: string[];
  expires_at: string;
};

type CaptureMode = "note" | "file";

function App() {
  const [spaces, setSpaces] = useState<Space[]>([]);
  const [threads, setThreads] = useState<Thread[]>([]);
  const [capsules, setCapsules] = useState<Capsule[]>([]);
  const [review, setReview] = useState<ReviewItem[]>([]);
  const [facts, setFacts] = useState<Fact[]>([]);
  const [commitments, setCommitments] = useState<Commitment[]>([]);
  const [graph, setGraph] = useState<GraphResponse>({ nodes: [], edges: [] });
  const [health, setHealth] = useState<Record<string, unknown>>({});
  const [selectedSpace, setSelectedSpace] = useState("space_work");
  const [selectedCapsuleId, setSelectedCapsuleId] = useState<string | null>(null);
  const [captureMode, setCaptureMode] = useState<CaptureMode>("note");
  const [captureTitle, setCaptureTitle] = useState("");
  const [captureText, setCaptureText] = useState("");
  const [captureFile, setCaptureFile] = useState<File | null>(null);
  const [sourceType, setSourceType] = useState("text_note");
  const [homeThreadId, setHomeThreadId] = useState("");
  const [participantsInput, setParticipantsInput] = useState("");
  const [privacyLevel, setPrivacyLevel] = useState("normal");
  const [packEligible, setPackEligible] = useState(true);
  const [realtimeEligible, setRealtimeEligible] = useState(true);
  const [allowInVaaani, setAllowInVaaani] = useState(true);
  const [askQuery, setAskQuery] = useState("");
  const [askResponse, setAskResponse] = useState<AskResponse | null>(null);
  const [packTitle, setPackTitle] = useState("Upcoming sync");
  const [packParticipants, setPackParticipants] = useState("");
  const [packDraft, setPackDraft] = useState<PackDraft | null>(null);
  const [loading, setLoading] = useState<string | null>(null);
  const [notice, setNotice] = useState("");

  const selectedSpaceThreads = useMemo(
    () => threads.filter((thread) => thread.space_id === selectedSpace),
    [threads, selectedSpace],
  );

  const activeCapsule = useMemo(
    () => capsules.find((capsule) => capsule.id === selectedCapsuleId) ?? capsules[0] ?? null,
    [capsules, selectedCapsuleId],
  );

  const qdrantStatus = health.qdrant && typeof health.qdrant === "object" ? (health.qdrant as Record<string, unknown>) : {};
  const currentFacts = facts.filter((fact) => fact.current_status === "current").length;
  const openCommitments = commitments.filter((commitment) => commitment.status === "open").length;
  const processedCapsules = capsules.filter((capsule) => capsule.processing_status === "processed").length;

  async function refresh() {
    const [healthData, spacesData, threadsData, capsulesData, reviewData, factsData, commitmentsData, graphData] =
      await Promise.all([
        api<Record<string, unknown>>("/health"),
        api<Space[]>("/spaces"),
        api<Thread[]>("/threads"),
        api<Capsule[]>("/capsules"),
        api<ReviewItem[]>("/review"),
        api<Fact[]>("/facts?status=all"),
        api<Commitment[]>("/commitments?status=all"),
        api<GraphResponse>("/graph"),
      ]);
    setHealth(healthData);
    setSpaces(spacesData);
    setThreads(threadsData);
    setCapsules(capsulesData);
    setReview(reviewData);
    setFacts(factsData);
    setCommitments(commitmentsData);
    setGraph(graphData);
    if (spacesData[0] && !spacesData.some((space) => space.id === selectedSpace)) {
      setSelectedSpace(spacesData[0].id);
    }
    if (capsulesData[0] && !capsulesData.some((capsule) => capsule.id === selectedCapsuleId)) {
      setSelectedCapsuleId(capsulesData[0].id);
    }
  }

  useEffect(() => {
    refresh().catch((error) => setNotice(error.message));
  }, []);

  async function capture() {
    const hasNote = captureMode === "note" && captureText.trim();
    const hasFile = captureMode === "file" && captureFile;
    if (!hasNote && !hasFile) return;

    setLoading("capture");
    try {
      if (captureMode === "file" && captureFile) {
        const form = new FormData();
        form.append("file", captureFile);
        form.append("space_id", selectedSpace);
        if (homeThreadId) form.append("home_thread_id", homeThreadId);
        form.append("privacy_level", privacyLevel);
        form.append("allow_in_vaaani", String(allowInVaaani));
        form.append("pack_eligible", String(packEligible));
        form.append("realtime_eligible", String(realtimeEligible));
        await api<Capsule>("/capsules/upload", { method: "POST", body: form });
        setCaptureFile(null);
      } else {
        await api<Capsule>("/capsules", {
          method: "POST",
          body: JSON.stringify({
            title: captureTitle || undefined,
            text: captureText,
            source_type: sourceType,
            source_app: "web_capture",
            space_id: selectedSpace,
            home_thread_id: homeThreadId || undefined,
            participants: splitList(participantsInput),
            privacy_level: privacyLevel,
            allow_in_vaaani: allowInVaaani,
            pack_eligible: packEligible,
            realtime_eligible: realtimeEligible,
            metadata: {
              capture_surface: "brain_workspace",
              entered_participants: splitList(participantsInput),
            },
          }),
        });
        setCaptureTitle("");
        setCaptureText("");
      }
      setNotice("Saved to Brain");
      setTimeout(() => refresh().catch(console.error), 650);
      setTimeout(() => refresh().catch(console.error), 1800);
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Capture failed");
    } finally {
      setLoading(null);
    }
  }

  async function decideReview(id: string, status: "approved" | "rejected" | "kept_as_note") {
    setLoading(id);
    try {
      await api(`/review/${id}`, { method: "POST", body: JSON.stringify({ status }) });
      await refresh();
    } finally {
      setLoading(null);
    }
  }

  async function ask() {
    if (!askQuery.trim()) return;
    setLoading("ask");
    try {
      const response = await api<AskResponse>("/ask", {
        method: "POST",
        body: JSON.stringify({ query: askQuery, space_id: selectedSpace }),
      });
      setAskResponse(response);
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Ask failed");
    } finally {
      setLoading(null);
    }
  }

  async function preparePack() {
    if (!packTitle.trim()) return;
    setLoading("pack");
    try {
      const response = await api<PackDraft>("/packs/prepare", {
        method: "POST",
        body: JSON.stringify({
          title: packTitle,
          space_id: selectedSpace,
          participant_names: splitList(packParticipants),
          thread_ids: homeThreadId ? [homeThreadId] : [],
        }),
      });
      setPackDraft(response);
      setNotice("Pack draft prepared");
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Pack preparation failed");
    } finally {
      setLoading(null);
    }
  }

  return (
    <main className="shell">
      <aside className="sidebar">
        <div className="brand">
          <span className="brand-mark">
            <Brain size={21} />
          </span>
          <div>
            <strong>Vaaani</strong>
            <small>Brain</small>
          </div>
        </div>

        <nav className="nav-list" aria-label="Workspace">
          <NavLink href="#capture" icon={<Plus size={17} />} label="Capture" />
          <NavLink href="#ask" icon={<Search size={17} />} label="Ask" />
          <NavLink href="#review" icon={<CircleAlert size={17} />} label="Review" />
          <NavLink href="#memory" icon={<Inbox size={17} />} label="Memory" />
          <NavLink href="#map" icon={<GitFork size={17} />} label="Map" />
        </nav>

        <div className="sidebar-block">
          <p className="eyebrow">Providers</p>
          <StatusPill icon={<Database size={15} />} label="Qdrant" active={Boolean(health.qdrant_configured)} />
          <StatusPill icon={<Network size={15} />} label="Cognee" active={Boolean(health.cognee_configured)} />
          <StatusPill icon={<Brain size={15} />} label="OpenRouter" active={Boolean(health.openrouter_configured)} />
        </div>
      </aside>

      <section className="workspace">
        <header className="topbar">
          <div className="top-title">
            <p className="eyebrow">Brain Workspace</p>
            <h1>Context Memory</h1>
          </div>
          <div className="top-actions">
            <label className="select-shell">
              <span>Space</span>
              <select value={selectedSpace} onChange={(event) => setSelectedSpace(event.target.value)}>
                {spaces.map((space) => (
                  <option key={space.id} value={space.id}>
                    {space.name}
                  </option>
                ))}
              </select>
            </label>
            <button className="icon-button" type="button" onClick={() => refresh()} title="Refresh" aria-label="Refresh">
              <RefreshCw size={18} />
            </button>
          </div>
        </header>

        {notice ? (
          <div className="notice">
            <ShieldCheck size={17} />
            <span>{notice}</span>
            <button type="button" onClick={() => setNotice("")} title="Dismiss" aria-label="Dismiss">
              <X size={16} />
            </button>
          </div>
        ) : null}

        <section className="metric-strip" aria-label="Brain metrics">
          <Metric icon={<Archive size={18} />} label="Capsules" value={capsules.length} detail={`${processedCapsules} processed`} />
          <Metric icon={<CircleAlert size={18} />} label="Review" value={review.length} detail="pending" tone={review.length ? "amber" : "green"} />
          <Metric icon={<Diamond size={18} />} label="Facts" value={currentFacts} detail={`${facts.length} total`} tone="blue" />
          <Metric icon={<Check size={18} />} label="Commitments" value={openCommitments} detail="open" tone="rose" />
          <Metric
            icon={<Database size={18} />}
            label="Retriever"
            value={stringValue(qdrantStatus.mode) || "qdrant"}
            detail={stringValue(qdrantStatus.collection) || "collection"}
            tone={health.qdrant_configured ? "green" : "amber"}
          />
        </section>

        <section className="workbench">
          <section className="panel capture-panel" id="capture">
            <PanelHeader eyebrow="Capture" title="Save to Brain" icon={<Mic size={20} />} />
            <div className="segmented" role="tablist" aria-label="Capture type">
              <button type="button" className={captureMode === "note" ? "active" : ""} onClick={() => setCaptureMode("note")}>
                <FileText size={16} />
                Note
              </button>
              <button type="button" className={captureMode === "file" ? "active" : ""} onClick={() => setCaptureMode("file")}>
                <Paperclip size={16} />
                File
              </button>
            </div>

            {captureMode === "note" ? (
              <div className="capture-stack">
                <input
                  value={captureTitle}
                  onChange={(event) => setCaptureTitle(event.target.value)}
                  placeholder="Title"
                  aria-label="Capsule title"
                />
                <textarea
                  value={captureText}
                  onChange={(event) => setCaptureText(event.target.value)}
                  placeholder="Paste meeting notes, transcript snippets, Google Keep text, or context."
                  aria-label="Capsule text"
                />
              </div>
            ) : (
              <label className={captureFile ? "dropzone has-file" : "dropzone"}>
                <UploadCloud size={22} />
                <span>{captureFile ? captureFile.name : "Choose a file"}</span>
                <input type="file" onChange={(event) => setCaptureFile(event.target.files?.[0] ?? null)} />
              </label>
            )}

            <div className="field-grid">
              <label>
                <span>Source</span>
                <select value={sourceType} onChange={(event) => setSourceType(event.target.value)} disabled={captureMode === "file"}>
                  <option value="text_note">Text note</option>
                  <option value="shared_text">Shared text</option>
                  <option value="voice_note">Voice note</option>
                  <option value="meeting_transcript">Transcript</option>
                  <option value="call_log">Call log</option>
                </select>
              </label>
              <label>
                <span>Home</span>
                <select value={homeThreadId} onChange={(event) => setHomeThreadId(event.target.value)}>
                  <option value="">Inbox</option>
                  {selectedSpaceThreads.map((thread) => (
                    <option key={thread.id} value={thread.id}>
                      {thread.name}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                <span>People</span>
                <input
                  value={participantsInput}
                  onChange={(event) => setParticipantsInput(event.target.value)}
                  placeholder="Marco, Sarah"
                />
              </label>
              <label>
                <span>Privacy</span>
                <select value={privacyLevel} onChange={(event) => setPrivacyLevel(event.target.value)}>
                  <option value="normal">Normal</option>
                  <option value="sensitive">Sensitive</option>
                  <option value="restricted">Restricted</option>
                </select>
              </label>
            </div>

            <div className="capture-footer">
              <div className="toggle-row">
                <Toggle label="Vaaani" checked={allowInVaaani} onChange={setAllowInVaaani} />
                <Toggle label="Pack" checked={packEligible} onChange={setPackEligible} />
                <Toggle label="Live" checked={realtimeEligible} onChange={setRealtimeEligible} />
              </div>
              <button type="button" className="primary" onClick={capture} disabled={loading === "capture"}>
                {loading === "capture" ? <Loader2 className="spin" size={18} /> : <Send size={18} />}
                Save
              </button>
            </div>
          </section>

          <section className="panel ask-panel" id="ask">
            <PanelHeader eyebrow="Ask" title="Brain Query" icon={<Search size={20} />} />
            <div className="ask-row">
              <input
                value={askQuery}
                onChange={(event) => setAskQuery(event.target.value)}
                onKeyDown={(event) => {
                  if (event.key === "Enter") ask();
                }}
                placeholder="What did I promise Marco?"
              />
              <button type="button" className="icon-button filled" onClick={ask} disabled={loading === "ask"} title="Ask" aria-label="Ask">
                {loading === "ask" ? <Loader2 className="spin" size={18} /> : <Send size={18} />}
              </button>
            </div>

            {askResponse ? (
              <div className="answer">
                <p>{askResponse.answer}</p>
                <div className="source-list">
                  {askResponse.sources.map((source) => (
                    <button key={`${source.capsule_id}-${source.chunk_id}`} type="button">
                      <FileText size={15} />
                      <span>{source.title}</span>
                      <small>{source.score.toFixed(2)}</small>
                    </button>
                  ))}
                </div>
                <div className="status-line">
                  {Object.entries(askResponse.retrieval_status).map(([key, value]) => (
                    <Badge key={key} icon={<Activity size={13} />} label={`${key}: ${String(value)}`} />
                  ))}
                </div>
              </div>
            ) : (
              <EmptyState label="No answer yet" />
            )}
          </section>

          <section className="panel review-panel" id="review">
            <PanelHeader eyebrow={`${review.length} pending`} title="Review Queue" icon={<CircleAlert size={20} />} />
            <div className="review-list">
              {review.slice(0, 4).map((item) => (
                <article className="review-item" key={item.id}>
                  <div className="item-topline">
                    <Badge icon={<CircleAlert size={13} />} label={item.impact_level} />
                    <Badge icon={<Diamond size={13} />} label={item.item_type} />
                  </div>
                  <h3>{item.title}</h3>
                  <p>{item.body}</p>
                  <div className="review-actions">
                    <button type="button" onClick={() => decideReview(item.id, "approved")} disabled={loading === item.id}>
                      <Check size={16} />
                      Approve
                    </button>
                    <button type="button" onClick={() => decideReview(item.id, "kept_as_note")} disabled={loading === item.id}>
                      <Link size={16} />
                      Note
                    </button>
                    <button type="button" onClick={() => decideReview(item.id, "rejected")} disabled={loading === item.id}>
                      <X size={16} />
                      Reject
                    </button>
                  </div>
                </article>
              ))}
              {!review.length ? <EmptyState label="Nothing needs review" /> : null}
            </div>
          </section>
        </section>

        <section className="memory-grid" id="memory">
          <section className="panel memory-panel">
            <PanelHeader eyebrow={`${capsules.length} capsules`} title="Memory Lane" icon={<Inbox size={20} />} />
            <div className="memory-list">
              {capsules.map((capsule) => (
                <button
                  type="button"
                  className={activeCapsule?.id === capsule.id ? "memory-row selected" : "memory-row"}
                  key={capsule.id}
                  onClick={() => setSelectedCapsuleId(capsule.id)}
                >
                  <span className="item-icon">
                    <SourceIcon type={capsule.source_type} />
                  </span>
                  <span className="memory-copy">
                    <strong>{capsule.title}</strong>
                    <small>{capsule.raw_text || capsule.normalized_text || "No text"}</small>
                  </span>
                  <ChevronRight size={16} />
                </button>
              ))}
              {!capsules.length ? <EmptyState label="Inbox is empty" /> : null}
            </div>
          </section>

          <section className="panel detail-panel">
            <PanelHeader eyebrow={activeCapsule ? relativeTime(activeCapsule.captured_at) : "Capsule"} title={activeCapsule?.title ?? "No capsule"} icon={<FileText size={20} />} />
            {activeCapsule ? (
              <>
                <div className="capsule-text">{activeCapsule.raw_text || activeCapsule.normalized_text}</div>
                <div className="metadata-grid">
                  <MetaCell label="Privacy" value={activeCapsule.privacy_level} icon={<Lock size={15} />} />
                  <MetaCell label="Processing" value={activeCapsule.processing_status} icon={<RefreshCw size={15} />} />
                  <MetaCell label="Source" value={activeCapsule.source_type} icon={<FileText size={15} />} />
                  <MetaCell label="Pack" value={activeCapsule.pack_eligible ? "eligible" : "blocked"} icon={<Layers3 size={15} />} />
                </div>
                <div className="chip-row">
                  {activeCapsule.participants.map((name) => (
                    <Badge key={name} icon={<UserRound size={13} />} label={name} />
                  ))}
                  {activeCapsule.entity_mentions.map((entity) => (
                    <Badge key={`${entity.entity_id}-${entity.name}`} icon={<Diamond size={13} />} label={entity.name} />
                  ))}
                </div>
              </>
            ) : (
              <EmptyState label="No capsule selected" />
            )}
          </section>
        </section>

        <section className="lower-grid">
          <section className="panel">
            <PanelHeader eyebrow={`${selectedSpaceThreads.length} active`} title="Threads" icon={<Layers3 size={20} />} />
            <div className="thread-grid">
              {selectedSpaceThreads.map((thread) => (
                <div className="thread-row" key={thread.id}>
                  <ThreadIcon type={thread.type} />
                  <span>{thread.name}</span>
                  <small>{thread.type}</small>
                </div>
              ))}
            </div>
          </section>

          <section className="panel">
            <PanelHeader eyebrow={`${facts.length} facts / ${commitments.length} commitments`} title="Current State" icon={<Diamond size={20} />} />
            <div className="state-list">
              {facts.slice(0, 4).map((fact) => (
                <div key={fact.id} className="state-row">
                  <Diamond size={15} />
                  <span>{fact.predicate}: {fact.object_value}</span>
                  <small>{fact.current_status}</small>
                </div>
              ))}
              {commitments.slice(0, 4).map((commitment) => (
                <div key={commitment.id} className="state-row">
                  <Check size={15} />
                  <span>{commitment.description}</span>
                  <small>{commitment.review_status}</small>
                </div>
              ))}
              {!facts.length && !commitments.length ? <EmptyState label="No structured state yet" /> : null}
            </div>
          </section>

          <section className="panel pack-panel">
            <PanelHeader eyebrow="Realtime-ready" title="Pack Draft" icon={<Radio size={20} />} />
            <div className="pack-form">
              <input value={packTitle} onChange={(event) => setPackTitle(event.target.value)} placeholder="Meeting title" />
              <input value={packParticipants} onChange={(event) => setPackParticipants(event.target.value)} placeholder="Participants" />
              <button type="button" className="primary" onClick={preparePack} disabled={loading === "pack"}>
                {loading === "pack" ? <Loader2 className="spin" size={18} /> : <Layers3 size={18} />}
                Prepare
              </button>
            </div>
            {packDraft ? (
              <div className="pack-summary">
                <MetaCell label="Capsules" value={String(packDraft.selected_capsule_ids.length)} icon={<Archive size={15} />} />
                <MetaCell label="Facts" value={String(packDraft.selected_fact_ids.length)} icon={<Diamond size={15} />} />
                <MetaCell label="Commitments" value={String(packDraft.selected_commitment_ids.length)} icon={<Check size={15} />} />
              </div>
            ) : (
              <EmptyState label="No Pack draft" />
            )}
          </section>
        </section>

        <section className="panel map-panel" id="map">
          <div className="map-header">
            <PanelHeader eyebrow={`${graph.nodes.length} nodes / ${graph.edges.length} edges`} title="Ego Graph" icon={<GitFork size={20} />} />
            <div className="legend" aria-label="Graph legend">
              <span><i className="legend-dot person" />People</span>
              <span><i className="legend-dot project" />Projects</span>
              <span><i className="legend-dot fact" />Facts</span>
              <span><i className="legend-dot capsule" />Capsules</span>
            </div>
          </div>
          <GraphView graph={graph} />
        </section>
      </section>
    </main>
  );
}

function NavLink({ href, icon, label }: { href: string; icon: React.ReactNode; label: string }) {
  return (
    <a href={href}>
      {icon}
      <span>{label}</span>
    </a>
  );
}

function PanelHeader({ eyebrow, title, icon }: { eyebrow: string; title: string; icon: React.ReactNode }) {
  return (
    <div className="panel-heading">
      <div>
        <p className="eyebrow">{eyebrow}</p>
        <h2>{title}</h2>
      </div>
      <span className="panel-icon">{icon}</span>
    </div>
  );
}

function Metric({ icon, label, value, detail, tone = "green" }: { icon: React.ReactNode; label: string; value: string | number; detail: string; tone?: string }) {
  return (
    <article className={`metric tone-${tone}`}>
      <span>{icon}</span>
      <div>
        <small>{label}</small>
        <strong>{value}</strong>
        <em>{detail}</em>
      </div>
    </article>
  );
}

function StatusPill({ icon, label, active }: { icon: React.ReactNode; label: string; active: boolean }) {
  return (
    <div className={active ? "status-pill active" : "status-pill"}>
      {icon}
      <span />
      <strong>{label}</strong>
    </div>
  );
}

function Toggle({ label, checked, onChange }: { label: string; checked: boolean; onChange: (value: boolean) => void }) {
  return (
    <label className="toggle">
      <input type="checkbox" checked={checked} onChange={(event) => onChange(event.target.checked)} />
      <span>{label}</span>
    </label>
  );
}

function Badge({ icon, label }: { icon: React.ReactNode; label: string }) {
  return (
    <span className="badge">
      {icon}
      {label}
    </span>
  );
}

function MetaCell({ icon, label, value }: { icon: React.ReactNode; label: string; value: string }) {
  return (
    <div className="meta-cell">
      {icon}
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  );
}

function EmptyState({ label }: { label: string }) {
  return <div className="empty-state">{label}</div>;
}

function ThreadIcon({ type }: { type: string }) {
  if (type === "person") return <UserRound size={17} />;
  if (type === "project" || type === "org") return <Square size={17} />;
  if (type === "topic" || type === "trip") return <Hexagon size={17} />;
  return <Inbox size={17} />;
}

function SourceIcon({ type }: { type: string }) {
  if (type === "voice_note") return <Mic size={17} />;
  if (type === "meeting_transcript" || type === "call_log") return <Radio size={17} />;
  if (type === "file") return <Paperclip size={17} />;
  return <FileText size={17} />;
}

function GraphView({ graph }: { graph: GraphResponse }) {
  const width = 920;
  const height = 360;
  const positions = useMemo(() => {
    const map = new Map<string, { x: number; y: number }>();
    graph.nodes.forEach((node, index) => {
      const angle = (Math.PI * 2 * index) / Math.max(graph.nodes.length, 1);
      const band = index % 3;
      const radius = node.type === "capsule" ? 138 + band * 16 : 96 + band * 22;
      map.set(node.id, {
        x: width / 2 + Math.cos(angle) * radius,
        y: height / 2 + Math.sin(angle) * radius,
      });
    });
    return map;
  }, [graph.nodes]);

  if (!graph.nodes.length) {
    return <div className="empty-state graph-empty">No graph state yet</div>;
  }

  return (
    <svg className="graph" viewBox={`0 0 ${width} ${height}`} role="img" aria-label="Brain graph preview">
      <defs>
        <marker id="arrow" markerWidth="8" markerHeight="8" refX="7" refY="3" orient="auto" markerUnits="strokeWidth">
          <path d="M0,0 L0,6 L7,3 z" fill="rgba(35, 45, 58, 0.42)" />
        </marker>
      </defs>
      {graph.edges.map((edge) => {
        const from = positions.get(edge.from_id);
        const to = positions.get(edge.to_id);
        if (!from || !to) return null;
        return (
          <line
            key={edge.id}
            x1={from.x}
            y1={from.y}
            x2={to.x}
            y2={to.y}
            className={edge.edge_type === "mentions" ? "edge dotted" : "edge"}
            markerEnd={edge.edge_type.includes("fact") ? "url(#arrow)" : undefined}
          />
        );
      })}
      {graph.nodes.map((node) => {
        const position = positions.get(node.id);
        if (!position) return null;
        return (
          <g key={node.id} transform={`translate(${position.x}, ${position.y})`}>
            <NodeShape type={node.type} />
            <text y="35" textAnchor="middle">
              {node.label.slice(0, 26)}
            </text>
          </g>
        );
      })}
    </svg>
  );
}

function NodeShape({ type }: { type: string }) {
  if (type === "person") return <circle r="17" className="node person" />;
  if (type === "project" || type === "org") return <rect x="-17" y="-17" width="34" height="34" className="node project" />;
  if (type === "fact") return <rect x="-14" y="-14" width="28" height="28" transform="rotate(45)" className="node fact" />;
  if (type === "topic" || type === "trip") return <polygon points="0,-19 16,-9 16,9 0,19 -16,9 -16,-9" className="node topic" />;
  return <circle r="9" className="node capsule" />;
}

function relativeTime(value: string) {
  const diff = Date.now() - new Date(value).getTime();
  const minutes = Math.max(0, Math.round(diff / 60000));
  if (minutes < 1) return "now";
  if (minutes < 60) return `${minutes}m`;
  const hours = Math.round(minutes / 60);
  if (hours < 24) return `${hours}h`;
  return `${Math.round(hours / 24)}d`;
}

function splitList(value: string) {
  return value
    .split(",")
    .map((item) => item.trim())
    .filter(Boolean);
}

function stringValue(value: unknown) {
  return typeof value === "string" ? value : "";
}

async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const isForm = init?.body instanceof FormData;
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: isForm
      ? init?.headers
      : {
          "Content-Type": "application/json",
          ...(init?.headers ?? {}),
        },
  });
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(detail || response.statusText);
  }
  return response.json() as Promise<T>;
}

createRoot(document.getElementById("root")!).render(<App />);
