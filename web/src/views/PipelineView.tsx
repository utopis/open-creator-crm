import React, { useCallback, useEffect, useState } from "react";
import { AlertCircle, Check, Download, GripVertical, Package, RefreshCw, ShieldAlert, Truck, X } from "lucide-react";
import { api, fmtCompact, fmtCurrency, fmtDate } from "../api";
import type { Creator, SeedingRequest, Stage } from "../types";
import { PlatformBadge, ScorePill, STAGE_LABELS } from "../components/Badges";

const STAGES: Stage[] = ["found", "contacted", "replied", "agreed", "seeded", "posted"];

interface Props {
  onSelectCreator: (id: number) => void;
  onDataChanged: () => void;
  refreshTick: number;
}

export const PipelineView: React.FC<Props> = ({ onSelectCreator, onDataChanged, refreshTick }) => {
  const [subTab, setSubTab] = useState<"kanban" | "seeding">("kanban");
  const [platformFilter, setPlatformFilter] = useState("all");
  const [seedingStatusFilter, setSeedingStatusFilter] = useState("all");
  const [columns, setColumns] = useState<Record<Stage, Creator[]>>({
    found: [],
    contacted: [],
    replied: [],
    agreed: [],
    seeded: [],
    posted: [],
  });
  const [summary, setSummary] = useState<
    { stage: Stage; count: number; total_followers: number; attributed_revenue: number }[]
  >([]);
  const [seedingRequests, setSeedingRequests] = useState<SeedingRequest[]>([]);
  const [expandedStages, setExpandedStages] = useState<Record<string, boolean>>({});
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [dragCreatorId, setDragCreatorId] = useState<number | null>(null);
  const [dragOverStage, setDragOverStage] = useState<Stage | null>(null);
  const [busyId, setBusyId] = useState<number | null>(null);
  const [toast, setToast] = useState<{ kind: "ok" | "error"; text: string } | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setLoadError(null);
    try {
      const [pRes, sRes] = await Promise.all([
        api.pipeline(platformFilter),
        api.seedingRequests(seedingStatusFilter),
      ]);
      setColumns(pRes.columns);
      setSummary(pRes.summary);
      setSeedingRequests(sRes.seeding_requests);
    } catch (e) {
      setLoadError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  }, [platformFilter, seedingStatusFilter]);

  useEffect(() => {
    load();
  }, [load, refreshTick]);

  const moveStage = async (creatorId: number, targetStage: Stage) => {
    setToast(null);
    try {
      await api.updateCreator(creatorId, { stage: targetStage });
      setToast({
        kind: "ok",
        text:
          targetStage === "agreed"
            ? "Moved creator to Agreed — created manual-approval seeding draft order request."
            : `Moved creator to ${STAGE_LABELS[targetStage]}.`,
      });
      await load();
      onDataChanged();
    } catch (e) {
      setToast({
        kind: "error",
        text: `Failed to move creator: ${e instanceof Error ? e.message : String(e)}`,
      });
    }
  };

  const handleDrop = async (targetStage: Stage) => {
    setDragOverStage(null);
    if (dragCreatorId === null) return;
    const id = dragCreatorId;
    setDragCreatorId(null);
    await moveStage(id, targetStage);
  };

  const updateSeedingStatus = async (reqId: number, status: "approved" | "shipped" | "cancelled") => {
    setBusyId(reqId);
    setToast(null);
    try {
      await api.updateSeedingRequest(reqId, { status });
      setToast({
        kind: "ok",
        text: `Seeding draft request #${reqId} marked ${status.replace("_", " ")}.`,
      });
      await load();
      onDataChanged();
    } catch (e) {
      setToast({
        kind: "error",
        text: `Failed to update seeding request: ${e instanceof Error ? e.message : String(e)}`,
      });
    } finally {
      setBusyId(null);
    }
  };

  const pendingCount = seedingRequests.filter((r) => r.status === "pending_approval").length;
  const csvHref =
    subTab === "kanban"
      ? `/api/pipeline?format=csv${platformFilter !== "all" ? `&platform=${encodeURIComponent(platformFilter)}` : ""}`
      : `/api/seeding?format=csv${seedingStatusFilter !== "all" ? `&status=${encodeURIComponent(seedingStatusFilter)}` : ""}`;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <button
            onClick={() => setSubTab("kanban")}
            className={`px-3 py-1.5 rounded-lg text-xs font-medium border transition-colors ${
              subTab === "kanban"
                ? "bg-emerald-600 text-white border-emerald-500"
                : "bg-white dark:bg-[#111114] text-zinc-600 dark:text-zinc-400 border-zinc-200 dark:border-zinc-800"
            }`}
          >
            CRM Kanban Board
          </button>
          <button
            onClick={() => setSubTab("seeding")}
            className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium border transition-colors ${
              subTab === "seeding"
                ? "bg-emerald-600 text-white border-emerald-500"
                : "bg-white dark:bg-[#111114] text-zinc-600 dark:text-zinc-400 border-zinc-200 dark:border-zinc-800"
            }`}
          >
            <Package className="w-3.5 h-3.5" />
            Seeding Draft Orders
            {pendingCount > 0 && (
              <span
                className={`px-1.5 py-0.5 rounded-full text-[10px] font-mono ${
                  subTab === "seeding"
                    ? "bg-white/20 text-white"
                    : "bg-amber-500/20 text-amber-700 dark:text-amber-300"
                }`}
              >
                {pendingCount}
              </span>
            )}
          </button>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {subTab === "kanban" ? (
            <select
              aria-label="Filter pipeline by platform"
              value={platformFilter}
              onChange={(e) => setPlatformFilter(e.target.value)}
              className="text-xs rounded-lg px-2.5 py-1.5 bg-white dark:bg-[#111114] border border-zinc-300 dark:border-zinc-800 text-zinc-900 dark:text-zinc-100"
            >
              <option value="all">All Platforms</option>
              <option value="tiktok">TikTok</option>
              <option value="instagram">Instagram</option>
              <option value="youtube">YouTube</option>
            </select>
          ) : (
            <select
              aria-label="Filter seeding requests by status"
              value={seedingStatusFilter}
              onChange={(e) => setSeedingStatusFilter(e.target.value)}
              className="text-xs rounded-lg px-2.5 py-1.5 bg-white dark:bg-[#111114] border border-zinc-300 dark:border-zinc-800 text-zinc-900 dark:text-zinc-100"
            >
              <option value="all">All Statuses</option>
              <option value="pending_approval">Pending Approval</option>
              <option value="approved">Approved</option>
              <option value="shipped">Shipped</option>
              <option value="cancelled">Cancelled</option>
            </select>
          )}
          <a
            href={csvHref}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-zinc-100 dark:bg-zinc-900 hover:bg-zinc-200 dark:hover:bg-zinc-800 border border-zinc-300 dark:border-zinc-800 text-zinc-800 dark:text-zinc-200"
          >
            <Download className="w-3.5 h-3.5" /> Export CSV
          </a>
        </div>
      </div>

      {toast && (
        <div
          className={`text-xs px-3.5 py-2 rounded-lg border ${
            toast.kind === "error"
              ? "bg-red-500/10 border-red-500/30 text-red-700 dark:text-red-300"
              : "bg-emerald-500/10 border-emerald-500/30 text-emerald-700 dark:text-emerald-300"
          }`}
        >
          {toast.text}
        </div>
      )}

      {loadError && (
        <div className="rounded-xl p-4 bg-red-500/10 border border-red-500/30 text-xs text-red-700 dark:text-red-300 flex items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <AlertCircle className="w-4 h-4 shrink-0" />
            <span>Failed to load pipeline: {loadError}</span>
          </div>
          <button
            onClick={load}
            className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-red-600 hover:bg-red-500 text-white font-medium"
          >
            <RefreshCw className="w-3.5 h-3.5" /> Retry
          </button>
        </div>
      )}

      {loading && summary.length === 0 ? (
        <div className="rounded-xl p-10 bg-white dark:bg-[#111114] border border-zinc-200 dark:border-zinc-800/80 text-center text-sm text-zinc-500">
          Loading CRM pipeline...
        </div>
      ) : subTab === "kanban" ? (
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-6 gap-3 items-start">
          {STAGES.map((stage) => {
            const items = columns[stage] || [];
            const meta = summary.find((s) => s.stage === stage);
            const isOver = dragOverStage === stage;
            const expanded = Boolean(expandedStages[stage]);
            const visibleItems = expanded ? items : items.slice(0, 25);
            return (
              <div
                key={stage}
                onDragOver={(e) => {
                  e.preventDefault();
                  setDragOverStage(stage);
                }}
                onDragLeave={() => setDragOverStage(null)}
                onDrop={() => handleDrop(stage)}
                className={`rounded-xl bg-zinc-100/70 dark:bg-[#0e0e11] border transition-colors flex flex-col max-h-[74vh] ${
                  isOver
                    ? "border-emerald-500 ring-1 ring-emerald-500/40"
                    : "border-zinc-200 dark:border-zinc-800/80"
                }`}
              >
                <div className="p-3 border-b border-zinc-200 dark:border-zinc-800/80 flex items-center justify-between">
                  <div>
                    <div className="text-xs font-semibold text-zinc-900 dark:text-zinc-100">
                      {STAGE_LABELS[stage]}
                    </div>
                    {meta && meta.attributed_revenue > 0 && (
                      <div className="text-[10px] font-mono text-emerald-600 dark:text-emerald-400">
                        {fmtCurrency(meta.attributed_revenue)}
                      </div>
                    )}
                  </div>
                  <span className="text-[11px] font-mono px-2 py-0.5 rounded-full bg-zinc-200 dark:bg-zinc-800 text-zinc-700 dark:text-zinc-300">
                    {items.length}
                  </span>
                </div>

                <div className="p-2 space-y-2 overflow-y-auto flex-1">
                  {items.length === 0 ? (
                    <div className="py-8 px-2 text-center text-[11px] text-zinc-500 border border-dashed border-zinc-300 dark:border-zinc-800 rounded-lg">
                      No creators in {STAGE_LABELS[stage]}. Drop a card here or update stage in a creator&apos;s profile.
                    </div>
                  ) : (
                    <>
                      {visibleItems.map((c) => (
                        <div
                          key={c.id}
                          draggable
                          onDragStart={() => setDragCreatorId(c.id)}
                          onDragEnd={() => {
                            setDragCreatorId(null);
                            setDragOverStage(null);
                          }}
                          onClick={() => onSelectCreator(c.id)}
                          className="group cursor-grab active:cursor-grabbing rounded-lg p-2.5 bg-white dark:bg-[#141418] border border-zinc-200 dark:border-zinc-800/90 hover:border-emerald-500/50 transition-colors space-y-2"
                        >
                          <div className="flex items-start justify-between gap-1">
                            <div className="min-w-0">
                              <div className="text-xs font-medium text-zinc-900 dark:text-zinc-100 truncate">
                                {c.display_name}
                              </div>
                              <div className="text-[10px] text-zinc-500 truncate">@{c.handle}</div>
                            </div>
                            <GripVertical className="w-3.5 h-3.5 text-zinc-400 opacity-50 group-hover:opacity-100 shrink-0" />
                          </div>
                          <div className="flex items-center justify-between gap-1">
                            <PlatformBadge platform={c.platform} />
                            <span className="text-[10px] font-mono text-zinc-500">
                              {fmtCompact(c.followers)} · {c.engagement_rate.toFixed(1)}%
                            </span>
                          </div>
                          <ScorePill score={c.score} />
                          {c.attributed_revenue > 0 && (
                            <div className="text-[10px] font-mono text-emerald-600 dark:text-emerald-400 pt-1 border-t border-zinc-200/70 dark:border-zinc-800/70 flex justify-between">
                              <span>{c.discount_code}</span>
                              <span>{fmtCurrency(c.attributed_revenue)}</span>
                            </div>
                          )}
                        </div>
                      ))}
                      {items.length > 25 && (
                        <button
                          type="button"
                          onClick={() =>
                            setExpandedStages((prev) => ({ ...prev, [stage]: !prev[stage] }))
                          }
                          className="w-full text-[11px] text-center text-emerald-600 dark:text-emerald-400 hover:underline py-1.5"
                        >
                          {expanded ? "Show fewer" : `Show all ${items.length} (+${items.length - 25} more)`}
                        </button>
                      )}
                    </>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      ) : (
        <div className="space-y-3">
          <div className="px-4 py-3 rounded-xl bg-amber-500/10 border border-amber-500/25 text-xs text-amber-800 dark:text-amber-300 flex items-center gap-2">
            <ShieldAlert className="w-4 h-4 shrink-0" />
            <span>
              <strong>Manual Approval Seeding Queue:</strong> Moving a creator to <code>Agreed</code> creates a local
              draft order request only. Open Creator CRM never places automated Shopify or fulfillment orders without
              operator approval.
            </span>
          </div>

          <div className="rounded-xl bg-white dark:bg-[#111114] border border-zinc-200 dark:border-zinc-800/80 overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-xs">
                <thead>
                  <tr className="text-left text-zinc-500 border-b border-zinc-200 dark:border-zinc-800 bg-zinc-50/70 dark:bg-[#0e0e11]">
                    <th className="px-4 py-2.5 font-medium">Creator</th>
                    <th className="px-4 py-2.5 font-medium">Product / SKU</th>
                    <th className="px-4 py-2.5 font-medium text-right">Est. COGS</th>
                    <th className="px-4 py-2.5 font-medium">Status</th>
                    <th className="px-4 py-2.5 font-medium">Created</th>
                    <th className="px-4 py-2.5 font-medium text-right">Manual Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-zinc-200/70 dark:divide-zinc-800/60">
                  {seedingRequests.length === 0 ? (
                    <tr>
                      <td colSpan={6} className="px-4 py-10 text-center text-zinc-500">
                        No seeding draft requests match this filter. Move a creator to <strong>Agreed</strong> or click{" "}
                        <strong>Draft Seeding</strong> in a creator&apos;s drawer to create one.
                      </td>
                    </tr>
                  ) : (
                    seedingRequests.map((r) => (
                      <tr key={r.id} className="hover:bg-zinc-50 dark:hover:bg-zinc-900/40">
                        <td
                          className="px-4 py-2.5 cursor-pointer"
                          onClick={() => onSelectCreator(r.creator_id)}
                        >
                          <div className="font-medium text-zinc-900 dark:text-zinc-100">{r.display_name}</div>
                          <div className="text-[11px] text-zinc-500">@{r.handle}</div>
                        </td>
                        <td className="px-4 py-2.5">
                          <div className="text-zinc-800 dark:text-zinc-200">{r.product_name}</div>
                          <div className="text-[11px] font-mono text-zinc-500">{r.sku}</div>
                        </td>
                        <td className="px-4 py-2.5 text-right font-mono">{fmtCurrency(r.estimated_cogs)}</td>
                        <td className="px-4 py-2.5">
                          <span
                            className={`inline-flex px-2 py-0.5 rounded-md text-[11px] font-medium border capitalize ${
                              r.status === "shipped"
                                ? "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border-emerald-500/30"
                                : r.status === "approved"
                                ? "bg-sky-500/15 text-sky-700 dark:text-sky-300 border-sky-500/30"
                                : r.status === "cancelled"
                                ? "bg-zinc-500/10 text-zinc-500 border-zinc-500/20"
                                : "bg-amber-500/15 text-amber-700 dark:text-amber-300 border-amber-500/30"
                            }`}
                          >
                            {r.status.replace("_", " ")}
                          </span>
                        </td>
                        <td className="px-4 py-2.5 text-zinc-500">{fmtDate(r.created_at)}</td>
                        <td className="px-4 py-2.5 text-right">
                          <div className="inline-flex items-center gap-1.5">
                            {r.status === "pending_approval" && (
                              <button
                                disabled={busyId === r.id}
                                onClick={() => updateSeedingStatus(r.id, "approved")}
                                className="inline-flex items-center gap-1 px-2 py-1 rounded bg-sky-500/15 text-sky-700 dark:text-sky-300 hover:bg-sky-500/25 text-[11px] font-medium disabled:opacity-50"
                              >
                                <Check className="w-3 h-3" /> Approve
                              </button>
                            )}
                            {(r.status === "pending_approval" || r.status === "approved") && (
                              <button
                                disabled={busyId === r.id}
                                onClick={() => updateSeedingStatus(r.id, "shipped")}
                                className="inline-flex items-center gap-1 px-2 py-1 rounded bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 hover:bg-emerald-500/25 text-[11px] font-medium disabled:opacity-50"
                              >
                                <Truck className="w-3 h-3" /> Mark Shipped
                              </button>
                            )}
                            {r.status !== "shipped" && r.status !== "cancelled" && (
                              <button
                                disabled={busyId === r.id}
                                onClick={() => updateSeedingStatus(r.id, "cancelled")}
                                title="Cancel seeding draft"
                                aria-label="Cancel seeding draft"
                                className="inline-flex items-center gap-1 px-2 py-1 rounded bg-zinc-200 dark:bg-zinc-800 text-zinc-600 dark:text-zinc-400 hover:text-red-500 text-[11px] disabled:opacity-50"
                              >
                                <X className="w-3 h-3" />
                              </button>
                            )}
                          </div>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
