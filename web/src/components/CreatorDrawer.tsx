import React, { useEffect, useState } from "react";
import {
  AlertCircle,
  AlertTriangle,
  CheckCircle2,
  ExternalLink,
  Mail,
  Package,
  Pencil,
  RefreshCw,
  Save,
  Search,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  Trash2,
  X,
} from "lucide-react";
import { api, fmtCompact, fmtCurrency, fmtDate } from "../api";
import type { CreatorDetailResponse, Stage } from "../types";
import { EmailStatusBadge, PlatformBadge, ScorePill, STAGE_LABELS, StageBadge } from "./Badges";

const STAGES: Stage[] = ["found", "contacted", "replied", "agreed", "seeded", "posted"];

interface Props {
  creatorId: number | null;
  onClose: () => void;
  onChanged: () => void;
}

export const CreatorDrawer: React.FC<Props> = ({ creatorId, onClose, onChanged }) => {
  const [detail, setDetail] = useState<CreatorDetailResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [busyAction, setBusyAction] = useState<string | null>(null);
  const [toast, setToast] = useState<{ kind: "ok" | "error"; text: string } | null>(null);
  const [confirmDelete, setConfirmDelete] = useState(false);

  // Inline edit form state
  const [editing, setEditing] = useState(false);
  const [editEmail, setEditEmail] = useState("");
  const [editNotes, setEditNotes] = useState("");
  const [editCode, setEditCode] = useState("");
  const [editRevenue, setEditRevenue] = useState("0");
  const [editOrders, setEditOrders] = useState("0");
  const [editViews, setEditViews] = useState("0");

  const syncEditFields = (data: CreatorDetailResponse) => {
    setEditEmail(data.creator.email ?? "");
    setEditNotes(data.creator.notes ?? "");
    setEditCode(data.creator.discount_code ?? "");
    setEditRevenue(String(data.creator.attributed_revenue ?? 0));
    setEditOrders(String(data.creator.attributed_orders ?? 0));
    setEditViews(String(data.creator.attributed_views ?? 0));
  };

  const load = async (id: number) => {
    setLoading(true);
    setLoadError(null);
    try {
      const data = await api.creatorDetail(id);
      setDetail(data);
      syncEditFields(data);
    } catch (e) {
      setLoadError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (creatorId !== null) {
      setConfirmDelete(false);
      setEditing(false);
      setToast(null);
      load(creatorId);
    } else {
      setDetail(null);
      setLoadError(null);
    }
  }, [creatorId]);

  useEffect(() => {
    if (creatorId === null) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [creatorId, onClose]);

  if (creatorId === null) return null;

  const runAction = async (label: string, fn: () => Promise<string | void>) => {
    setBusyAction(label);
    setToast(null);
    try {
      const msg = await fn();
      if (msg) setToast({ kind: "ok", text: msg });
      await load(creatorId);
      onChanged();
    } catch (e) {
      setToast({ kind: "error", text: e instanceof Error ? e.message : String(e) });
    } finally {
      setBusyAction(null);
    }
  };

  const handleSaveEdit = async (e: React.FormEvent) => {
    e.preventDefault();
    await runAction("save-edit", async () => {
      await api.updateCreator(creatorId, {
        email: editEmail.trim() || null,
        notes: editNotes,
        discount_code: editCode.trim() || null,
        attributed_revenue: Math.max(0, Number(editRevenue) || 0),
        attributed_orders: Math.max(0, Math.floor(Number(editOrders) || 0)),
        attributed_views: Math.max(0, Math.floor(Number(editViews) || 0)),
      });
      setEditing(false);
      return "Creator profile updated.";
    });
  };

  const handleDelete = async () => {
    setBusyAction("delete");
    try {
      await api.deleteCreator(creatorId);
      onChanged();
      onClose();
    } catch (e) {
      setToast({
        kind: "error",
        text: `Error deleting creator: ${e instanceof Error ? e.message : String(e)}`,
      });
      setBusyAction(null);
    }
  };

  const c = detail?.creator;
  const b = c?.score_breakdown;

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end bg-black/60 backdrop-blur-[2px]"
      onClick={onClose}
      role="dialog"
      aria-modal="true"
    >
      <div
        className="w-full max-w-2xl h-full bg-white dark:bg-[#0e0e11] border-l border-zinc-200 dark:border-zinc-800/80 shadow-2xl overflow-y-auto flex flex-col"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="sticky top-0 z-10 flex items-center justify-between px-4 sm:px-6 py-4 bg-white/95 dark:bg-[#0e0e11]/95 backdrop-blur border-b border-zinc-200 dark:border-zinc-800/80">
          <div className="flex items-center gap-3 min-w-0">
            <div className="w-10 h-10 rounded-full bg-emerald-500/15 border border-emerald-500/30 text-emerald-600 dark:text-emerald-400 flex items-center justify-center font-semibold text-sm shrink-0">
              {c?.avatar_seed || "CR"}
            </div>
            <div className="min-w-0">
              <div className="flex items-center gap-2">
                <h2 className="font-semibold text-base text-zinc-900 dark:text-zinc-100 truncate">
                  {c ? c.display_name : loadError ? "Failed to load creator" : "Loading creator..."}
                </h2>
                {c && <PlatformBadge platform={c.platform} />}
              </div>
              {c && (
                <a
                  href={c.profile_url}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1 text-xs text-zinc-500 hover:text-emerald-500 transition-colors"
                >
                  @{c.handle} <ExternalLink className="w-3 h-3" />
                </a>
              )}
            </div>
          </div>
          <button
            onClick={onClose}
            aria-label="Close drawer"
            className="p-2 rounded-lg text-zinc-500 hover:text-zinc-900 dark:hover:text-zinc-100 hover:bg-zinc-100 dark:hover:bg-zinc-800/70"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {loading && !detail ? (
          <div className="p-10 text-center text-sm text-zinc-500">Loading creator profile...</div>
        ) : loadError && !detail ? (
          <div className="p-6">
            <div className="rounded-xl p-4 bg-red-500/10 border border-red-500/30 text-xs text-red-700 dark:text-red-300 flex items-center justify-between gap-3">
              <div className="flex items-center gap-2">
                <AlertCircle className="w-4 h-4 shrink-0" />
                <span>{loadError}</span>
              </div>
              <button
                onClick={() => load(creatorId)}
                className="px-3 py-1.5 rounded-lg bg-red-600 text-white font-medium hover:bg-red-500"
              >
                Retry
              </button>
            </div>
          </div>
        ) : c ? (
          <div className="p-4 sm:p-6 space-y-5 flex-1">
            {toast && (
              <div
                className={`px-3.5 py-2.5 rounded-lg text-xs border flex items-center gap-2 ${
                  toast.kind === "error"
                    ? "bg-red-500/10 border-red-500/30 text-red-700 dark:text-red-300"
                    : "bg-emerald-500/10 border-emerald-500/30 text-emerald-700 dark:text-emerald-300"
                }`}
              >
                {toast.kind === "error" ? (
                  <AlertCircle className="w-4 h-4 shrink-0" />
                ) : (
                  <CheckCircle2 className="w-4 h-4 shrink-0" />
                )}
                <span>{toast.text}</span>
              </div>
            )}

            {/* Quick Stage & Actions */}
            <div className="flex flex-wrap items-center gap-2">
              <div className="flex items-center gap-2 mr-auto">
                <span className="text-xs text-zinc-500">Stage</span>
                <select
                  value={c.stage}
                  disabled={busyAction !== null}
                  onChange={(e) =>
                    runAction("stage", async () => {
                      await api.updateCreator(c.id, { stage: e.target.value as Stage });
                      return `Stage updated to ${STAGE_LABELS[e.target.value as Stage]}`;
                    })
                  }
                  className="text-xs font-medium rounded-lg px-2.5 py-1.5 bg-zinc-100 dark:bg-zinc-900 border border-zinc-300 dark:border-zinc-700 text-zinc-900 dark:text-zinc-100 focus:outline-none focus:border-emerald-500"
                >
                  {STAGES.map((st) => (
                    <option key={st} value={st}>
                      {STAGE_LABELS[st]}
                    </option>
                  ))}
                </select>
                <StageBadge stage={c.stage} />
              </div>

              <button
                disabled={busyAction !== null}
                onClick={() =>
                  runAction("extract", async () => {
                    const res = await api.extractContacts(c.id);
                    return `Extracted ${res.extracted.emails.length} email(s) and ${res.extracted.links.length} link(s) from bio/links.`;
                  })
                }
                className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-xs font-medium bg-zinc-100 dark:bg-zinc-900 hover:bg-zinc-200 dark:hover:bg-zinc-800 border border-zinc-300 dark:border-zinc-700 text-zinc-800 dark:text-zinc-200 disabled:opacity-50"
              >
                <Search className="w-3.5 h-3.5 text-emerald-500" />
                {busyAction === "extract" ? "Extracting..." : "Extract Contacts"}
              </button>

              <button
                disabled={busyAction !== null}
                onClick={() =>
                  runAction("verify", async () => {
                    const res = await api.verifyEmail(c.id);
                    return `Email verified (${res.verification.provider}): ${res.verification.status} — ${res.verification.details}`;
                  })
                }
                className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-xs font-medium bg-zinc-100 dark:bg-zinc-900 hover:bg-zinc-200 dark:hover:bg-zinc-800 border border-zinc-300 dark:border-zinc-700 text-zinc-800 dark:text-zinc-200 disabled:opacity-50"
              >
                <Mail className="w-3.5 h-3.5 text-emerald-500" />
                {busyAction === "verify" ? "Verifying..." : "Verify Email"}
              </button>

              <button
                disabled={busyAction !== null}
                onClick={() =>
                  runAction("rescore", async () => {
                    const res = await api.rescoreCreator(c.id);
                    return `Re-scored: ${res.scoring.score}/100 (${res.scoring.tier})`;
                  })
                }
                className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-xs font-medium bg-zinc-100 dark:bg-zinc-900 hover:bg-zinc-200 dark:hover:bg-zinc-800 border border-zinc-300 dark:border-zinc-700 text-zinc-800 dark:text-zinc-200 disabled:opacity-50"
              >
                <Sparkles className="w-3.5 h-3.5 text-emerald-500" />
                {busyAction === "rescore" ? "Scoring..." : "Rescore"}
              </button>

              <button
                disabled={busyAction !== null}
                onClick={() =>
                  runAction("crm", async () => {
                    const res = await api.syncCrm(c.id);
                    return res.sync.message;
                  })
                }
                className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-xs font-medium bg-zinc-100 dark:bg-zinc-900 hover:bg-zinc-200 dark:hover:bg-zinc-800 border border-zinc-300 dark:border-zinc-700 text-zinc-800 dark:text-zinc-200 disabled:opacity-50"
              >
                <RefreshCw className="w-3.5 h-3.5 text-emerald-500" />
                Sync CRM
              </button>

              <button
                disabled={busyAction !== null}
                onClick={() =>
                  runAction("seeding", async () => {
                    await api.createSeedingRequest(c.id, {
                      product_name: "Solmere 18k Waterproof Rope Chain & Pearl Hoop Set",
                      sku: "SLM-ROPE-18K-SET",
                      estimated_cogs: 28.5,
                      notes: "Manual draft order request created from Creator Profile (no Shopify call).",
                    });
                    return "Created manual-approval seeding draft request.";
                  })
                }
                className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-xs font-medium bg-emerald-600 hover:bg-emerald-500 text-white disabled:opacity-50"
              >
                <Package className="w-3.5 h-3.5" />
                Draft Seeding
              </button>
            </div>

            {/* KPI Tiles */}
            <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2.5">
              {[
                { label: "Followers", val: fmtCompact(c.followers) },
                { label: "Avg Views", val: fmtCompact(c.avg_views) },
                { label: "ER %", val: `${c.engagement_rate.toFixed(1)}%` },
                { label: "Views / Fol", val: `${c.view_follower_ratio.toFixed(2)}x` },
                { label: "Fit Score", val: `${c.score.toFixed(0)}/100` },
                { label: "Attr. Rev", val: c.attributed_revenue > 0 ? fmtCurrency(c.attributed_revenue) : "—" },
              ].map((m) => (
                <div
                  key={m.label}
                  className="rounded-lg p-2.5 bg-zinc-50 dark:bg-[#141418] border border-zinc-200 dark:border-zinc-800/80"
                >
                  <div className="text-[10px] uppercase tracking-wider text-zinc-500">{m.label}</div>
                  <div className="text-sm font-semibold font-mono mt-0.5 text-zinc-900 dark:text-zinc-100">
                    {m.val}
                  </div>
                </div>
              ))}
            </div>

            {/* Bio, Contacts & Inline Edit */}
            <div className="rounded-xl p-4 bg-zinc-50 dark:bg-[#141418] border border-zinc-200 dark:border-zinc-800/80 space-y-3">
              <div className="flex items-center justify-between gap-2">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-zinc-500">Bio &amp; Contacts</h3>
                <div className="flex items-center gap-2">
                  <span className="text-[11px] px-2 py-0.5 rounded bg-zinc-200/70 dark:bg-zinc-800 text-zinc-700 dark:text-zinc-300">
                    {c.niche}
                  </span>
                  <span className="text-[11px] font-mono text-zinc-500">{c.country_guess}</span>
                  <button
                    type="button"
                    onClick={() => {
                      if (!editing && detail) syncEditFields(detail);
                      setEditing((v) => !v);
                    }}
                    className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[11px] font-medium bg-zinc-200/70 dark:bg-zinc-800 text-zinc-700 dark:text-zinc-300 hover:text-emerald-600 dark:hover:text-emerald-400"
                  >
                    <Pencil className="w-3 h-3" /> {editing ? "Cancel" : "Edit"}
                  </button>
                </div>
              </div>
              <p className="text-xs text-zinc-700 dark:text-zinc-300 leading-relaxed">{c.bio || "No bio stored."}</p>

              {editing ? (
                <form onSubmit={handleSaveEdit} className="space-y-3 pt-2 border-t border-zinc-200 dark:border-zinc-800/80">
                  <div className="grid sm:grid-cols-2 gap-2.5 text-xs">
                    <div>
                      <label className="text-[11px] text-zinc-500 block mb-1">Email</label>
                      <input
                        type="email"
                        value={editEmail}
                        onChange={(e) => setEditEmail(e.target.value)}
                        placeholder="creator@domain.com"
                        className="w-full rounded-lg px-2.5 py-1.5 bg-white dark:bg-[#0b0b0e] border border-zinc-300 dark:border-zinc-700 text-zinc-900 dark:text-zinc-100 font-mono text-xs"
                      />
                    </div>
                    <div>
                      <label className="text-[11px] text-zinc-500 block mb-1">Discount Code</label>
                      <input
                        type="text"
                        value={editCode}
                        onChange={(e) => setEditCode(e.target.value)}
                        placeholder="CREATOR15"
                        className="w-full rounded-lg px-2.5 py-1.5 bg-white dark:bg-[#0b0b0e] border border-zinc-300 dark:border-zinc-700 text-zinc-900 dark:text-zinc-100 font-mono text-xs"
                      />
                    </div>
                  </div>
                  <div className="grid grid-cols-3 gap-2 text-xs">
                    <div>
                      <label className="text-[11px] text-zinc-500 block mb-1">Attr. Views</label>
                      <input
                        type="number"
                        min={0}
                        value={editViews}
                        onChange={(e) => setEditViews(e.target.value)}
                        className="w-full rounded-lg px-2.5 py-1.5 bg-white dark:bg-[#0b0b0e] border border-zinc-300 dark:border-zinc-700 text-zinc-900 dark:text-zinc-100 font-mono text-xs"
                      />
                    </div>
                    <div>
                      <label className="text-[11px] text-zinc-500 block mb-1">Attr. Orders</label>
                      <input
                        type="number"
                        min={0}
                        value={editOrders}
                        onChange={(e) => setEditOrders(e.target.value)}
                        className="w-full rounded-lg px-2.5 py-1.5 bg-white dark:bg-[#0b0b0e] border border-zinc-300 dark:border-zinc-700 text-zinc-900 dark:text-zinc-100 font-mono text-xs"
                      />
                    </div>
                    <div>
                      <label className="text-[11px] text-zinc-500 block mb-1">Attr. Revenue ($)</label>
                      <input
                        type="number"
                        min={0}
                        step="0.01"
                        value={editRevenue}
                        onChange={(e) => setEditRevenue(e.target.value)}
                        className="w-full rounded-lg px-2.5 py-1.5 bg-white dark:bg-[#0b0b0e] border border-zinc-300 dark:border-zinc-700 text-zinc-900 dark:text-zinc-100 font-mono text-xs"
                      />
                    </div>
                  </div>
                  <div>
                    <label className="text-[11px] text-zinc-500 block mb-1">Notes</label>
                    <textarea
                      rows={2}
                      value={editNotes}
                      onChange={(e) => setEditNotes(e.target.value)}
                      className="w-full rounded-lg px-2.5 py-1.5 bg-white dark:bg-[#0b0b0e] border border-zinc-300 dark:border-zinc-700 text-zinc-900 dark:text-zinc-100 text-xs"
                    />
                  </div>
                  <div className="flex justify-end gap-2">
                    <button
                      type="button"
                      onClick={() => setEditing(false)}
                      className="px-3 py-1.5 rounded-lg text-xs text-zinc-600 dark:text-zinc-400 hover:bg-zinc-200 dark:hover:bg-zinc-800"
                    >
                      Cancel
                    </button>
                    <button
                      type="submit"
                      disabled={busyAction !== null}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold bg-emerald-600 hover:bg-emerald-500 text-white disabled:opacity-50"
                    >
                      <Save className="w-3.5 h-3.5" />
                      {busyAction === "save-edit" ? "Saving..." : "Save Changes"}
                    </button>
                  </div>
                </form>
              ) : (
                <div className="grid sm:grid-cols-2 gap-3 pt-2 border-t border-zinc-200 dark:border-zinc-800/80">
                  <div>
                    <div className="text-[11px] text-zinc-500 mb-1">Email Contact</div>
                    <div className="flex items-center gap-2 flex-wrap">
                      <span className="text-xs font-mono text-zinc-900 dark:text-zinc-100 break-all">
                        {c.email || "No email found"}
                      </span>
                      <EmailStatusBadge status={c.email_status} />
                      {c.unsubscribed && (
                        <span className="text-[10px] px-1.5 py-0.5 rounded bg-red-500/15 text-red-500 dark:text-red-400 border border-red-500/30">
                          Unsubscribed
                        </span>
                      )}
                    </div>
                    {c.email_verification?.details && (
                      <div className="text-[11px] text-zinc-500 mt-1">{c.email_verification.details}</div>
                    )}
                  </div>
                  <div>
                    <div className="text-[11px] text-zinc-500 mb-1">CRM &amp; Attribution</div>
                    <div className="text-xs text-zinc-700 dark:text-zinc-300 space-y-0.5">
                      <div>
                        Krayin Lead: <span className="font-mono">{c.krayin_lead_id || "Not synced"}</span>
                      </div>
                      {(c.discount_code || c.attributed_orders > 0 || c.attributed_revenue > 0) && (
                        <div>
                          Code: <span className="font-mono text-emerald-600 dark:text-emerald-400">{c.discount_code || "—"}</span> ·{" "}
                          {c.attributed_orders} orders · {fmtCompact(c.attributed_views)} views
                        </div>
                      )}
                      {c.notes && <div className="text-[11px] text-zinc-500 pt-1">Note: {c.notes}</div>}
                    </div>
                  </div>
                </div>
              )}
            </div>

            {/* Score Breakdown */}
            <div className="rounded-xl p-4 bg-zinc-50 dark:bg-[#141418] border border-zinc-200 dark:border-zinc-800/80 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-zinc-500">
                  Fit Score Breakdown ({b?.classifier || "rule_based"})
                </h3>
                <div className="flex items-center gap-2">
                  {c.brand_safety_status === "safe" ? (
                    <span className="inline-flex items-center gap-1 text-[11px] text-emerald-600 dark:text-emerald-400">
                      <ShieldCheck className="w-3.5 h-3.5" /> Brand Safe
                    </span>
                  ) : (
                    <span className="inline-flex items-center gap-1 text-[11px] text-amber-600 dark:text-amber-400">
                      <ShieldAlert className="w-3.5 h-3.5" /> {c.brand_safety_status.toUpperCase()}
                    </span>
                  )}
                  <ScorePill score={c.score} />
                </div>
              </div>

              <div className="grid sm:grid-cols-2 gap-3 text-xs">
                {[
                  {
                    label: "Engagement Rate",
                    pts: b?.engagement_rate?.points ?? 0,
                    max: b?.engagement_rate?.max ?? 30,
                    meta: b?.engagement_rate?.value ?? `${c.engagement_rate}%`,
                  },
                  {
                    label: "Views / Followers",
                    pts: b?.view_follower_ratio?.points ?? 0,
                    max: b?.view_follower_ratio?.max ?? 25,
                    meta: b?.view_follower_ratio?.value ?? `${c.view_follower_ratio}x`,
                  },
                  {
                    label: "Niche Keyword Fit",
                    pts: b?.niche_match?.points ?? 0,
                    max: b?.niche_match?.max ?? 25,
                    meta: `${b?.niche_match?.matched_keywords?.length ?? 0} keywords`,
                  },
                  {
                    label: "Safety & Contactability",
                    pts: b?.brand_safety_and_contact?.points ?? 0,
                    max: b?.brand_safety_and_contact?.max ?? 20,
                    meta: `${c.brand_safety_status} / ${c.email_status}`,
                  },
                ].map((row) => (
                  <div key={row.label} className="space-y-1">
                    <div className="flex justify-between">
                      <span className="text-zinc-600 dark:text-zinc-400">{row.label}</span>
                      <span className="font-mono text-zinc-900 dark:text-zinc-200">
                        {row.pts}/{row.max} <span className="text-zinc-500">({row.meta})</span>
                      </span>
                    </div>
                    <div className="h-1.5 rounded-full bg-zinc-200 dark:bg-zinc-800 overflow-hidden">
                      <div
                        className="h-full rounded-full bg-emerald-500"
                        style={{ width: `${Math.min(100, (row.pts / row.max) * 100)}%` }}
                      />
                    </div>
                  </div>
                ))}
              </div>

              {b?.niche_match?.matched_keywords && b.niche_match.matched_keywords.length > 0 && (
                <div className="flex flex-wrap gap-1.5 pt-1">
                  {b.niche_match.matched_keywords.map((kw) => (
                    <span
                      key={kw}
                      className="text-[11px] px-2 py-0.5 rounded-md bg-emerald-500/10 text-emerald-700 dark:text-emerald-300 border border-emerald-500/20"
                    >
                      #{kw}
                    </span>
                  ))}
                </div>
              )}

              {c.brand_safety_flags.length > 0 && (
                <div className="p-2.5 rounded-lg bg-amber-500/10 border border-amber-500/25 text-xs text-amber-700 dark:text-amber-300 space-y-1">
                  {c.brand_safety_flags.map((flag, idx) => (
                    <div key={idx} className="flex items-center gap-1.5">
                      <AlertTriangle className="w-3.5 h-3.5 shrink-0" />
                      <span>{flag}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Seeding Drafts & Outbox Summary */}
            {(detail.seeding_requests.length > 0 || detail.outbox.length > 0) && (
              <div className="grid sm:grid-cols-2 gap-3">
                <div className="rounded-xl p-4 bg-zinc-50 dark:bg-[#141418] border border-zinc-200 dark:border-zinc-800/80 space-y-2">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-zinc-500">
                    Seeding Requests ({detail.seeding_requests.length})
                  </h3>
                  {detail.seeding_requests.length === 0 ? (
                    <div className="text-xs text-zinc-500">No seeding drafts yet.</div>
                  ) : (
                    <div className="space-y-2">
                      {detail.seeding_requests.slice(0, 4).map((sr) => (
                        <div key={sr.id} className="text-xs border-b last:border-0 border-zinc-200/70 dark:border-zinc-800/70 pb-1.5 last:pb-0">
                          <div className="font-medium text-zinc-800 dark:text-zinc-200 truncate">{sr.product_name}</div>
                          <div className="text-[11px] text-zinc-500 font-mono flex justify-between">
                            <span>{sr.sku}</span>
                            <span className="capitalize">{sr.status.replace(/_/g, " ")}</span>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                <div className="rounded-xl p-4 bg-zinc-50 dark:bg-[#141418] border border-zinc-200 dark:border-zinc-800/80 space-y-2">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-zinc-500">
                    Outbox Messages ({detail.outbox.length})
                  </h3>
                  {detail.outbox.length === 0 ? (
                    <div className="text-xs text-zinc-500">No outreach messages logged.</div>
                  ) : (
                    <div className="space-y-2">
                      {detail.outbox.slice(0, 4).map((m) => (
                        <div key={m.id} className="text-xs border-b last:border-0 border-zinc-200/70 dark:border-zinc-800/70 pb-1.5 last:pb-0">
                          <div className="font-medium text-zinc-800 dark:text-zinc-200 truncate">{m.subject}</div>
                          <div className="text-[11px] text-zinc-500 font-mono flex justify-between">
                            <span>Step {m.step_number}</span>
                            <span>{m.status.replace(/_/g, " ")}</span>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            )}

            {/* Recent Posts */}
            <div className="rounded-xl bg-zinc-50 dark:bg-[#141418] border border-zinc-200 dark:border-zinc-800/80 overflow-hidden">
              <div className="px-4 py-3 border-b border-zinc-200 dark:border-zinc-800/80 flex items-center justify-between gap-2">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-zinc-500">
                  Recent Posts ({detail.posts.length})
                </h3>
                <span className="text-[11px] text-zinc-500">Used for Avg Views &amp; &#123;recent_video&#125;</span>
              </div>
              <div className="divide-y divide-zinc-200 dark:divide-zinc-800/70">
                {detail.posts.map((p) => (
                  <div key={p.id} className="px-4 py-2.5 flex flex-wrap items-center justify-between gap-2 text-xs">
                    <div className="min-w-0 flex-1">
                      <div className="font-medium text-zinc-900 dark:text-zinc-100 truncate">{p.title}</div>
                      <div className="text-[11px] text-zinc-500">{fmtDate(p.published_at)}</div>
                    </div>
                    <div className="flex items-center gap-3 font-mono text-[11px] text-zinc-600 dark:text-zinc-400 shrink-0">
                      <span>{fmtCompact(p.views)} views</span>
                      <span>{fmtCompact(p.likes)} likes</span>
                      <span>{fmtCompact(p.comments)} cmts</span>
                    </div>
                  </div>
                ))}
                {detail.posts.length === 0 && (
                  <div className="px-4 py-4 text-xs text-zinc-500">No recent posts cached.</div>
                )}
              </div>
            </div>

            {/* Timeline */}
            <div className="rounded-xl p-4 bg-zinc-50 dark:bg-[#141418] border border-zinc-200 dark:border-zinc-800/80 space-y-3">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-zinc-500">Activity Timeline</h3>
              {detail.timeline.length === 0 ? (
                <div className="text-xs text-zinc-500">No activity events logged yet.</div>
              ) : (
                <div className="space-y-2.5">
                  {detail.timeline.map((ev) => (
                    <div key={ev.id} className="flex items-start gap-2.5 text-xs">
                      <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 mt-1.5 shrink-0" />
                      <div className="flex-1 min-w-0">
                        <div className="text-zinc-800 dark:text-zinc-200">{ev.summary}</div>
                        <div className="text-[11px] text-zinc-500">
                          {ev.event_type} · {fmtDate(ev.created_at)}
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* GDPR / Privacy Delete-on-request */}
            <div className="rounded-xl p-4 bg-red-500/5 border border-red-500/20 flex flex-wrap items-center justify-between gap-4">
              <div>
                <div className="text-xs font-semibold text-red-600 dark:text-red-400">
                  Privacy &amp; GDPR Delete-on-Request
                </div>
                <div className="text-[11px] text-zinc-600 dark:text-zinc-400 mt-0.5">
                  Permanently purges this creator&apos;s email, posts, outbox history, and seeding records.
                </div>
              </div>
              {!confirmDelete ? (
                <button
                  onClick={() => setConfirmDelete(true)}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-red-500/15 hover:bg-red-500/25 text-red-600 dark:text-red-400 border border-red-500/30 shrink-0"
                >
                  <Trash2 className="w-3.5 h-3.5" />
                  Delete Data
                </button>
              ) : (
                <div className="flex items-center gap-2 shrink-0">
                  <button
                    onClick={() => setConfirmDelete(false)}
                    className="px-2.5 py-1.5 rounded-lg text-xs text-zinc-500 hover:bg-zinc-200 dark:hover:bg-zinc-800"
                  >
                    Cancel
                  </button>
                  <button
                    disabled={busyAction === "delete"}
                    onClick={handleDelete}
                    className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-red-600 hover:bg-red-500 text-white"
                  >
                    {busyAction === "delete" ? "Purging..." : "Confirm Purge"}
                  </button>
                </div>
              )}
            </div>
          </div>
        ) : null}
      </div>
    </div>
  );
};
