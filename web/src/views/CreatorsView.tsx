import React, { useCallback, useEffect, useMemo, useState } from "react";
import {
  AlertCircle,
  ArrowDown,
  ArrowUp,
  ChevronLeft,
  ChevronRight,
  Compass,
  Download,
  Loader2,
  MailPlus,
  Plus,
  RefreshCw,
  RotateCcw,
  Search,
  ShieldAlert,
  X,
} from "lucide-react";
import { api, fmtCompact } from "../api";
import type { Creator, DiscoveryJob, Platform, Sequence } from "../types";
import { EmailStatusBadge, PlatformBadge, ScorePill, StageBadge } from "../components/Badges";

interface Props {
  onSelectCreator: (id: number) => void;
  onDataChanged: () => void;
  refreshTick: number;
}

const NICHES = [
  "all",
  "waterproof-jewelry",
  "clean-beauty",
  "grwm-lifestyle",
  "minimalist-fashion",
  "coastal-aesthetic",
  "everyday-luxury",
];

const PAGE_SIZE = 50;

export const CreatorsView: React.FC<Props> = ({ onSelectCreator, onDataChanged, refreshTick }) => {
  const [creators, setCreators] = useState<Creator[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [sequences, setSequences] = useState<Sequence[]>([]);
  const [jobs, setJobs] = useState<DiscoveryJob[]>([]);

  // Filters & Pagination
  const [search, setSearch] = useState("");
  const [platform, setPlatform] = useState("all");
  const [stage, setStage] = useState("all");
  const [emailStatus, setEmailStatus] = useState("all");
  const [niche, setNiche] = useState("all");
  const [minScore, setMinScore] = useState("");
  const [minFollowers, setMinFollowers] = useState("");
  const [sortBy, setSortBy] = useState("score");
  const [sortDir, setSortDir] = useState<"asc" | "desc">("desc");
  const [page, setPage] = useState(0);

  // Selection for bulk enrollment
  const [selectedIds, setSelectedIds] = useState<number[]>([]);
  const [enrollSeqId, setEnrollSeqId] = useState<number | "">("");
  const [enrolling, setEnrolling] = useState(false);
  const [enrollToast, setEnrollToast] = useState<{ kind: "ok" | "error"; text: string } | null>(null);

  // Discovery launcher state
  const [discPlatform, setDiscPlatform] = useState<Platform>("youtube");
  const [discKeywords, setDiscKeywords] = useState("waterproof jewelry, gold hoops, grwm");
  const [discMinF, setDiscMinF] = useState(10000);
  const [discMaxF, setDiscMaxF] = useState(250000);
  const [discRunning, setDiscRunning] = useState(false);
  const [discNotice, setDiscNotice] = useState<{ kind: "ok" | "error"; text: string } | null>(null);

  // Add Creator Modal state
  const [showAddModal, setShowAddModal] = useState(false);
  const [addSaving, setAddSaving] = useState(false);
  const [addError, setAddError] = useState<string | null>(null);
  const [newCreator, setNewCreator] = useState({
    platform: "tiktok" as Platform,
    handle: "",
    display_name: "",
    niche: "waterproof-jewelry",
    followers: 25000,
    avg_views: 12000,
    engagement_rate: 4.8,
    email: "",
    bio: "",
    notes: "",
  });

  // Reset to first page and clear stale selection when filters change
  useEffect(() => {
    setPage(0);
    setSelectedIds([]);
  }, [search, platform, stage, emailStatus, niche, minScore, minFollowers, sortBy, sortDir]);

  useEffect(() => {
    if (!showAddModal) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setShowAddModal(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [showAddModal]);

  const fetchCreators = useCallback(async () => {
    setLoading(true);
    setLoadError(null);
    try {
      const res = await api.creators({
        search: search || undefined,
        platform,
        stage,
        email_status: emailStatus,
        niche,
        min_score: minScore ? Number(minScore) : undefined,
        min_followers: minFollowers ? Number(minFollowers) : undefined,
        sort_by: sortBy,
        sort_dir: sortDir,
        limit: PAGE_SIZE,
        offset: page * PAGE_SIZE,
      });
      setCreators(res.creators);
      setTotal(res.total);
    } catch (e) {
      setLoadError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  }, [search, platform, stage, emailStatus, niche, minScore, minFollowers, sortBy, sortDir, page]);

  useEffect(() => {
    fetchCreators();
  }, [fetchCreators, refreshTick]);

  useEffect(() => {
    api
      .sequences()
      .then((res) => {
        setSequences(res.sequences);
        if (res.sequences.length > 0 && enrollSeqId === "") {
          setEnrollSeqId(res.sequences[0].id);
        }
      })
      .catch(() => {});
    api
      .discoveryJobs()
      .then((res) => setJobs(res.jobs))
      .catch(() => {});
  }, [refreshTick]);

  const toggleSort = (col: string) => {
    if (sortBy === col) {
      setSortDir((d) => (d === "desc" ? "asc" : "desc"));
    } else {
      setSortBy(col);
      setSortDir("desc");
    }
  };

  const hasActiveFilters = Boolean(
    search ||
      platform !== "all" ||
      stage !== "all" ||
      emailStatus !== "all" ||
      niche !== "all" ||
      minScore ||
      minFollowers
  );

  const clearFilters = () => {
    setSearch("");
    setPlatform("all");
    setStage("all");
    setEmailStatus("all");
    setNiche("all");
    setMinScore("");
    setMinFollowers("");
  };

  const csvUrl = useMemo(() => {
    const qs = new URLSearchParams({ format: "csv", sort_by: sortBy, sort_dir: sortDir });
    if (search) qs.set("search", search);
    if (platform !== "all") qs.set("platform", platform);
    if (stage !== "all") qs.set("stage", stage);
    if (emailStatus !== "all") qs.set("email_status", emailStatus);
    if (niche !== "all") qs.set("niche", niche);
    if (minScore) qs.set("min_score", minScore);
    if (minFollowers) qs.set("min_followers", minFollowers);
    return `/api/creators?${qs.toString()}`;
  }, [search, platform, stage, emailStatus, niche, minScore, minFollowers, sortBy, sortDir]);

  const runDiscovery = async (e: React.FormEvent) => {
    e.preventDefault();
    const keywords = discKeywords
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);
    if (keywords.length === 0) {
      setDiscNotice({ kind: "error", text: "Enter at least one keyword, hashtag, or handle." });
      return;
    }
    if (discMinF > discMaxF) {
      setDiscNotice({ kind: "error", text: "Min followers cannot be greater than max followers." });
      return;
    }
    setDiscRunning(true);
    setDiscNotice(null);
    try {
      const res = await api.discover({
        platform: discPlatform,
        keywords,
        min_followers: discMinF,
        max_followers: discMaxF,
        limit: 8,
      });
      setDiscNotice({
        kind: "ok",
        text: `${res.job.message} Found ${res.job.found_count} (${res.job.new_count} new${res.job.cached ? ", cache hit" : ""}).`,
      });
      await fetchCreators();
      const j = await api.discoveryJobs();
      setJobs(j.jobs);
      onDataChanged();
    } catch (err) {
      setDiscNotice({
        kind: "error",
        text: `Discovery failed: ${err instanceof Error ? err.message : String(err)}`,
      });
    } finally {
      setDiscRunning(false);
    }
  };

  const handleBulkEnroll = async () => {
    if (!enrollSeqId || selectedIds.length === 0) return;
    setEnrolling(true);
    setEnrollToast(null);
    try {
      const res = await api.enrollSequence(Number(enrollSeqId), selectedIds);
      setEnrollToast({
        kind: "ok",
        text: `Enrolled ${res.enrolled_count} creator(s) into sequence (${res.skipped.length} skipped — missing/invalid/already enrolled). Daily cap: ${res.sent_today}/${res.daily_cap}.`,
      });
      setSelectedIds([]);
      await fetchCreators();
      onDataChanged();
    } catch (err) {
      setEnrollToast({
        kind: "error",
        text: `Enroll error: ${err instanceof Error ? err.message : String(err)}`,
      });
    } finally {
      setEnrolling(false);
    }
  };

  const handleAddCreator = async (e: React.FormEvent) => {
    e.preventDefault();
    setAddSaving(true);
    setAddError(null);
    try {
      const res = await api.createCreator({
        platform: newCreator.platform,
        handle: newCreator.handle,
        display_name: newCreator.display_name,
        niche: newCreator.niche,
        followers: Number(newCreator.followers) || 0,
        avg_views: Number(newCreator.avg_views) || 0,
        engagement_rate: Number(newCreator.engagement_rate) || 0,
        email: newCreator.email.trim() || null,
        bio: newCreator.bio,
        notes: newCreator.notes,
      });
      setShowAddModal(false);
      setNewCreator({
        platform: "tiktok",
        handle: "",
        display_name: "",
        niche: "waterproof-jewelry",
        followers: 25000,
        avg_views: 12000,
        engagement_rate: 4.8,
        email: "",
        bio: "",
        notes: "",
      });
      setEnrollToast({
        kind: "ok",
        text: `Added @${res.creator.handle} (Fit Score ${res.creator.score.toFixed(0)}/100).`,
      });
      await fetchCreators();
      onDataChanged();
    } catch (err) {
      setAddError(err instanceof Error ? err.message : String(err));
    } finally {
      setAddSaving(false);
    }
  };

  const allSelected = creators.length > 0 && creators.every((c) => selectedIds.includes(c.id));
  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));
  const rangeStart = total === 0 ? 0 : page * PAGE_SIZE + 1;
  const rangeEnd = Math.min(total, (page + 1) * PAGE_SIZE);

  const SortIcon = ({ col }: { col: string }) =>
    sortBy === col ? (
      sortDir === "desc" ? (
        <ArrowDown className="w-3 h-3 inline ml-0.5 text-emerald-500" />
      ) : (
        <ArrowUp className="w-3 h-3 inline ml-0.5 text-emerald-500" />
      )
    ) : null;

  return (
    <div className="space-y-5">
      {/* Discovery Runner Card */}
      <form
        onSubmit={runDiscovery}
        className="rounded-xl p-4 bg-white dark:bg-[#111114] border border-zinc-200 dark:border-zinc-800/80 space-y-3"
      >
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-2">
            <Compass className="w-4 h-4 text-emerald-500 shrink-0" />
            <h2 className="text-sm font-semibold text-zinc-900 dark:text-zinc-100">
              Creator Discovery Worker
            </h2>
            <span className="text-[11px] text-zinc-500">
              Keywords, hashtags, or competitor handles → auto-extract contacts &amp; score
            </span>
          </div>
          {jobs[0] && (
            <span className="text-[11px] font-mono text-zinc-500">
              Last job: {jobs[0].platform} · {jobs[0].found_count} found ({jobs[0].mode})
            </span>
          )}
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-12 gap-2.5">
          <select
            aria-label="Discovery platform"
            value={discPlatform}
            onChange={(e) => setDiscPlatform(e.target.value as Platform)}
            className="md:col-span-2 text-xs rounded-lg px-3 py-2 bg-zinc-50 dark:bg-[#0b0b0e] border border-zinc-300 dark:border-zinc-800 text-zinc-900 dark:text-zinc-100"
          >
            <option value="youtube">YouTube Data API</option>
            <option value="tiktok">TikTok (TikTokApi)</option>
            <option value="instagram">Instagram (Instaloader)</option>
          </select>

          <input
            type="text"
            aria-label="Discovery keywords"
            value={discKeywords}
            onChange={(e) => setDiscKeywords(e.target.value)}
            placeholder="waterproof jewelry, #goldstack, @competitor"
            className="sm:col-span-2 md:col-span-4 text-xs rounded-lg px-3 py-2 bg-zinc-50 dark:bg-[#0b0b0e] border border-zinc-300 dark:border-zinc-800 text-zinc-900 dark:text-zinc-100 focus:outline-none focus:border-emerald-500"
          />

          <input
            type="number"
            min={0}
            aria-label="Minimum followers"
            value={discMinF}
            onChange={(e) => setDiscMinF(Number(e.target.value))}
            placeholder="Min followers"
            className="md:col-span-2 text-xs rounded-lg px-2.5 py-2 bg-zinc-50 dark:bg-[#0b0b0e] border border-zinc-300 dark:border-zinc-800 text-zinc-900 dark:text-zinc-100 font-mono"
            title="Min followers"
          />

          <input
            type="number"
            min={100}
            aria-label="Maximum followers"
            value={discMaxF}
            onChange={(e) => setDiscMaxF(Number(e.target.value))}
            placeholder="Max followers"
            className="md:col-span-2 text-xs rounded-lg px-2.5 py-2 bg-zinc-50 dark:bg-[#0b0b0e] border border-zinc-300 dark:border-zinc-800 text-zinc-900 dark:text-zinc-100 font-mono"
            title="Max followers"
          />

          <button
            type="submit"
            disabled={discRunning}
            className="sm:col-span-2 md:col-span-2 inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-lg text-xs font-semibold bg-emerald-600 hover:bg-emerald-500 text-white disabled:opacity-50"
          >
            {discRunning ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Compass className="w-3.5 h-3.5" />}
            {discRunning ? "Discovering..." : "Run Discovery"}
          </button>
        </div>

        {discNotice && (
          <div
            className={`text-xs px-3 py-2 rounded-lg border ${
              discNotice.kind === "error"
                ? "bg-red-500/10 border-red-500/30 text-red-700 dark:text-red-300"
                : "bg-emerald-500/10 border-emerald-500/25 text-emerald-700 dark:text-emerald-300"
            }`}
          >
            {discNotice.text}
          </div>
        )}
      </form>

      {/* Filter & Bulk Action Bar */}
      <div className="rounded-xl p-4 bg-white dark:bg-[#111114] border border-zinc-200 dark:border-zinc-800/80 space-y-3">
        <div className="flex flex-wrap items-center gap-2">
          <div className="relative flex-1 min-w-[180px]">
            <Search className="w-3.5 h-3.5 text-zinc-500 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search handle, name, bio, or email..."
              className="w-full text-xs rounded-lg pl-8 pr-3 py-2 bg-zinc-50 dark:bg-[#0b0b0e] border border-zinc-300 dark:border-zinc-800 text-zinc-900 dark:text-zinc-100 focus:outline-none focus:border-emerald-500"
            />
          </div>

          <select
            aria-label="Filter by platform"
            value={platform}
            onChange={(e) => setPlatform(e.target.value)}
            className="text-xs rounded-lg px-2.5 py-2 bg-zinc-50 dark:bg-[#0b0b0e] border border-zinc-300 dark:border-zinc-800 text-zinc-900 dark:text-zinc-100"
          >
            <option value="all">All Platforms</option>
            <option value="tiktok">TikTok</option>
            <option value="instagram">Instagram</option>
            <option value="youtube">YouTube</option>
          </select>

          <select
            aria-label="Filter by stage"
            value={stage}
            onChange={(e) => setStage(e.target.value)}
            className="text-xs rounded-lg px-2.5 py-2 bg-zinc-50 dark:bg-[#0b0b0e] border border-zinc-300 dark:border-zinc-800 text-zinc-900 dark:text-zinc-100"
          >
            <option value="all">All Stages</option>
            <option value="found">Found</option>
            <option value="contacted">Contacted</option>
            <option value="replied">Replied</option>
            <option value="agreed">Agreed</option>
            <option value="seeded">Seeded</option>
            <option value="posted">Posted</option>
          </select>

          <select
            aria-label="Filter by email status"
            value={emailStatus}
            onChange={(e) => setEmailStatus(e.target.value)}
            className="text-xs rounded-lg px-2.5 py-2 bg-zinc-50 dark:bg-[#0b0b0e] border border-zinc-300 dark:border-zinc-800 text-zinc-900 dark:text-zinc-100"
          >
            <option value="all">Any Email Status</option>
            <option value="safe">Safe (Verified)</option>
            <option value="risky">Risky</option>
            <option value="invalid">Invalid</option>
            <option value="unknown">Unknown</option>
          </select>

          <select
            aria-label="Filter by niche"
            value={niche}
            onChange={(e) => setNiche(e.target.value)}
            className="text-xs rounded-lg px-2.5 py-2 bg-zinc-50 dark:bg-[#0b0b0e] border border-zinc-300 dark:border-zinc-800 text-zinc-900 dark:text-zinc-100"
          >
            {NICHES.map((n) => (
              <option key={n} value={n}>
                {n === "all" ? "All Niches" : n}
              </option>
            ))}
          </select>

          <input
            type="number"
            min={0}
            max={100}
            value={minScore}
            onChange={(e) => setMinScore(e.target.value)}
            placeholder="Min Score"
            className="w-24 text-xs rounded-lg px-2.5 py-2 bg-zinc-50 dark:bg-[#0b0b0e] border border-zinc-300 dark:border-zinc-800 text-zinc-900 dark:text-zinc-100 font-mono"
          />

          <input
            type="number"
            min={0}
            value={minFollowers}
            onChange={(e) => setMinFollowers(e.target.value)}
            placeholder="Min Foll."
            className="w-24 text-xs rounded-lg px-2.5 py-2 bg-zinc-50 dark:bg-[#0b0b0e] border border-zinc-300 dark:border-zinc-800 text-zinc-900 dark:text-zinc-100 font-mono"
          />

          {hasActiveFilters && (
            <button
              type="button"
              onClick={clearFilters}
              className="inline-flex items-center gap-1 px-2.5 py-2 rounded-lg text-xs text-zinc-600 dark:text-zinc-400 hover:text-zinc-900 dark:hover:text-zinc-100 hover:bg-zinc-100 dark:hover:bg-zinc-800"
            >
              <RotateCcw className="w-3.5 h-3.5" /> Clear
            </button>
          )}

          <button
            type="button"
            onClick={() => {
              setAddError(null);
              setShowAddModal(true);
            }}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-semibold bg-emerald-600 hover:bg-emerald-500 text-white"
          >
            <Plus className="w-3.5 h-3.5" /> Add Creator
          </button>

          <a
            href={csvUrl}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-medium bg-zinc-100 dark:bg-zinc-900 hover:bg-zinc-200 dark:hover:bg-zinc-800 border border-zinc-300 dark:border-zinc-800 text-zinc-800 dark:text-zinc-200"
          >
            <Download className="w-3.5 h-3.5" /> Export CSV
          </a>
        </div>

        {/* Bulk Enroll Bar */}
        {selectedIds.length > 0 && (
          <div className="flex flex-wrap items-center justify-between gap-2 px-3 py-2 rounded-lg bg-emerald-500/10 border border-emerald-500/30">
            <span className="text-xs font-medium text-emerald-700 dark:text-emerald-300">
              {selectedIds.length} creator(s) selected
            </span>
            <div className="flex flex-wrap items-center gap-2">
              <select
                value={enrollSeqId}
                onChange={(e) => setEnrollSeqId(Number(e.target.value))}
                className="text-xs rounded-lg px-2.5 py-1.5 bg-white dark:bg-[#0b0b0e] border border-emerald-500/40 text-zinc-900 dark:text-zinc-100"
              >
                {sequences.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </select>
              <button
                type="button"
                disabled={enrolling || !enrollSeqId}
                onClick={handleBulkEnroll}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold bg-emerald-600 hover:bg-emerald-500 text-white disabled:opacity-50"
              >
                <MailPlus className="w-3.5 h-3.5" /> {enrolling ? "Enrolling..." : "Enroll in Sequence"}
              </button>
            </div>
          </div>
        )}

        {enrollToast && (
          <div
            className={`text-xs px-3 py-2 rounded-lg border ${
              enrollToast.kind === "error"
                ? "bg-red-500/10 border-red-500/30 text-red-700 dark:text-red-300"
                : "bg-emerald-500/10 border-emerald-500/25 text-emerald-700 dark:text-emerald-300"
            }`}
          >
            {enrollToast.text}
          </div>
        )}
      </div>

      {/* Error State */}
      {loadError && (
        <div className="rounded-xl p-4 bg-red-500/10 border border-red-500/30 text-xs text-red-700 dark:text-red-300 flex items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <AlertCircle className="w-4 h-4 shrink-0" />
            <span>Failed to load creators: {loadError}</span>
          </div>
          <button
            onClick={fetchCreators}
            className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-red-600 hover:bg-red-500 text-white font-medium"
          >
            <RefreshCw className="w-3.5 h-3.5" /> Retry
          </button>
        </div>
      )}

      {/* Creators Table */}
      <div className="rounded-xl bg-white dark:bg-[#111114] border border-zinc-200 dark:border-zinc-800/80 overflow-hidden">
        <div className="px-4 py-2.5 border-b border-zinc-200 dark:border-zinc-800/80 flex flex-wrap items-center justify-between gap-2 text-xs text-zinc-500">
          <span>
            Showing{" "}
            <strong className="text-zinc-900 dark:text-zinc-100">
              {rangeStart}–{rangeEnd}
            </strong>{" "}
            of <strong className="text-zinc-900 dark:text-zinc-100">{total}</strong> creators
          </span>
          <span className="hidden sm:inline">Click any row to inspect posts, score breakdown, contacts &amp; GDPR purge</span>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead>
              <tr className="text-left text-zinc-500 border-b border-zinc-200 dark:border-zinc-800 bg-zinc-50/70 dark:bg-[#0e0e11]">
                <th className="px-3 py-2.5 w-8">
                  <input
                    type="checkbox"
                    aria-label="Select all visible creators"
                    checked={allSelected}
                    onChange={(e) =>
                      setSelectedIds(e.target.checked ? creators.map((c) => c.id) : [])
                    }
                    className="rounded border-zinc-400 dark:border-zinc-700 accent-emerald-500"
                  />
                </th>
                <th className="px-3 py-2.5 font-medium cursor-pointer" onClick={() => toggleSort("display_name")}>
                  Creator <SortIcon col="display_name" />
                </th>
                <th className="px-3 py-2.5 font-medium">Platform</th>
                <th className="px-3 py-2.5 font-medium text-right cursor-pointer" onClick={() => toggleSort("followers")}>
                  Followers <SortIcon col="followers" />
                </th>
                <th className="px-3 py-2.5 font-medium text-right cursor-pointer" onClick={() => toggleSort("avg_views")}>
                  Avg Views <SortIcon col="avg_views" />
                </th>
                <th className="px-3 py-2.5 font-medium text-right cursor-pointer" onClick={() => toggleSort("engagement_rate")}>
                  ER % <SortIcon col="engagement_rate" />
                </th>
                <th className="px-3 py-2.5 font-medium cursor-pointer" onClick={() => toggleSort("score")}>
                  Fit Score <SortIcon col="score" />
                </th>
                <th className="px-3 py-2.5 font-medium">Email Status</th>
                <th className="px-3 py-2.5 font-medium">Stage</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-zinc-200/70 dark:divide-zinc-800/60">
              {loading ? (
                <tr>
                  <td colSpan={9} className="px-4 py-10 text-center text-zinc-500">
                    Loading creators...
                  </td>
                </tr>
              ) : creators.length === 0 ? (
                <tr>
                  <td colSpan={9} className="px-4 py-10 text-center text-zinc-500">
                    No creators match those filters. Try clearing filters, adding a creator, or running a discovery job
                    above.
                  </td>
                </tr>
              ) : (
                creators.map((c) => {
                  const checked = selectedIds.includes(c.id);
                  return (
                    <tr
                      key={c.id}
                      onClick={() => onSelectCreator(c.id)}
                      className="cursor-pointer hover:bg-zinc-50 dark:hover:bg-zinc-900/50 transition-colors"
                    >
                      <td
                        className="px-3 py-2.5"
                        onClick={(e) => {
                          e.stopPropagation();
                        }}
                      >
                        <input
                          type="checkbox"
                          aria-label={`Select ${c.display_name}`}
                          checked={checked}
                          onChange={(e) =>
                            setSelectedIds((prev) =>
                              e.target.checked ? [...prev, c.id] : prev.filter((id) => id !== c.id)
                            )
                          }
                          className="rounded border-zinc-400 dark:border-zinc-700 accent-emerald-500"
                        />
                      </td>
                      <td className="px-3 py-2.5">
                        <div className="flex items-center gap-2">
                          <div>
                            <div className="font-medium text-zinc-900 dark:text-zinc-100 flex items-center gap-1.5">
                              {c.display_name}
                              {c.brand_safety_status !== "safe" && (
                                <ShieldAlert
                                  className="w-3.5 h-3.5 text-amber-500"
                                  aria-label={`Brand safety: ${c.brand_safety_status}`}
                                />
                              )}
                            </div>
                            <div className="text-[11px] text-zinc-500">
                              @{c.handle} · {c.niche}
                            </div>
                          </div>
                        </div>
                      </td>
                      <td className="px-3 py-2.5">
                        <PlatformBadge platform={c.platform} />
                      </td>
                      <td className="px-3 py-2.5 text-right font-mono">{fmtCompact(c.followers)}</td>
                      <td className="px-3 py-2.5 text-right font-mono">
                        {fmtCompact(c.avg_views)}
                        <span className="text-[10px] text-zinc-500 ml-1">({c.view_follower_ratio.toFixed(2)}x)</span>
                      </td>
                      <td className="px-3 py-2.5 text-right font-mono">{c.engagement_rate.toFixed(1)}%</td>
                      <td className="px-3 py-2.5">
                        <ScorePill score={c.score} />
                      </td>
                      <td className="px-3 py-2.5">
                        <div className="flex items-center gap-1.5">
                          <EmailStatusBadge status={c.email_status} />
                        </div>
                      </td>
                      <td className="px-3 py-2.5">
                        <StageBadge stage={c.stage} />
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>

        {/* Pagination Footer */}
        {total > PAGE_SIZE && (
          <div className="px-4 py-3 border-t border-zinc-200 dark:border-zinc-800/80 flex items-center justify-between text-xs text-zinc-500">
            <span>
              Page <strong className="text-zinc-900 dark:text-zinc-100">{page + 1}</strong> of{" "}
              <strong className="text-zinc-900 dark:text-zinc-100">{totalPages}</strong>
            </span>
            <div className="flex items-center gap-1.5">
              <button
                type="button"
                disabled={page === 0}
                onClick={() => setPage((p) => Math.max(0, p - 1))}
                className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-zinc-100 dark:bg-zinc-900 hover:bg-zinc-200 dark:hover:bg-zinc-800 border border-zinc-300 dark:border-zinc-800 text-zinc-800 dark:text-zinc-200 disabled:opacity-40"
              >
                <ChevronLeft className="w-3.5 h-3.5" /> Prev
              </button>
              <button
                type="button"
                disabled={page + 1 >= totalPages}
                onClick={() => setPage((p) => Math.min(totalPages - 1, p + 1))}
                className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-zinc-100 dark:bg-zinc-900 hover:bg-zinc-200 dark:hover:bg-zinc-800 border border-zinc-300 dark:border-zinc-800 text-zinc-800 dark:text-zinc-200 disabled:opacity-40"
              >
                Next <ChevronRight className="w-3.5 h-3.5" />
              </button>
            </div>
          </div>
        )}
      </div>

      {/* Add Creator Modal */}
      {showAddModal && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4"
          onClick={() => setShowAddModal(false)}
          role="dialog"
          aria-modal="true"
        >
          <form
            onSubmit={handleAddCreator}
            onClick={(e) => e.stopPropagation()}
            className="w-full max-w-lg rounded-xl bg-white dark:bg-[#111114] border border-zinc-200 dark:border-zinc-800 p-5 space-y-4 shadow-2xl max-h-[90vh] overflow-y-auto"
          >
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold text-zinc-900 dark:text-zinc-100">Add Creator Manually</h3>
              <button
                type="button"
                onClick={() => setShowAddModal(false)}
                className="p-1.5 rounded-lg text-zinc-500 hover:bg-zinc-100 dark:hover:bg-zinc-800"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            {addError && (
              <div className="px-3 py-2 rounded-lg text-xs bg-red-500/10 border border-red-500/30 text-red-700 dark:text-red-300">
                {addError}
              </div>
            )}

            <div className="grid sm:grid-cols-2 gap-3 text-xs">
              <div>
                <label className="text-[11px] text-zinc-500 block mb-1">Platform</label>
                <select
                  value={newCreator.platform}
                  onChange={(e) => setNewCreator({ ...newCreator, platform: e.target.value as Platform })}
                  className="w-full rounded-lg px-2.5 py-2 bg-zinc-50 dark:bg-[#0b0b0e] border border-zinc-300 dark:border-zinc-800 text-zinc-900 dark:text-zinc-100"
                >
                  <option value="tiktok">TikTok</option>
                  <option value="instagram">Instagram</option>
                  <option value="youtube">YouTube</option>
                </select>
              </div>
              <div>
                <label className="text-[11px] text-zinc-500 block mb-1">Handle *</label>
                <input
                  required
                  type="text"
                  value={newCreator.handle}
                  onChange={(e) => setNewCreator({ ...newCreator, handle: e.target.value })}
                  placeholder="mayastudio"
                  className="w-full rounded-lg px-2.5 py-2 bg-zinc-50 dark:bg-[#0b0b0e] border border-zinc-300 dark:border-zinc-800 text-zinc-900 dark:text-zinc-100 font-mono"
                />
              </div>
              <div>
                <label className="text-[11px] text-zinc-500 block mb-1">Display Name *</label>
                <input
                  required
                  type="text"
                  value={newCreator.display_name}
                  onChange={(e) => setNewCreator({ ...newCreator, display_name: e.target.value })}
                  placeholder="Maya Mercer"
                  className="w-full rounded-lg px-2.5 py-2 bg-zinc-50 dark:bg-[#0b0b0e] border border-zinc-300 dark:border-zinc-800 text-zinc-900 dark:text-zinc-100"
                />
              </div>
              <div>
                <label className="text-[11px] text-zinc-500 block mb-1">Niche</label>
                <select
                  value={newCreator.niche}
                  onChange={(e) => setNewCreator({ ...newCreator, niche: e.target.value })}
                  className="w-full rounded-lg px-2.5 py-2 bg-zinc-50 dark:bg-[#0b0b0e] border border-zinc-300 dark:border-zinc-800 text-zinc-900 dark:text-zinc-100"
                >
                  {NICHES.filter((n) => n !== "all").map((n) => (
                    <option key={n} value={n}>
                      {n}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="text-[11px] text-zinc-500 block mb-1">Followers</label>
                <input
                  type="number"
                  min={0}
                  value={newCreator.followers}
                  onChange={(e) => setNewCreator({ ...newCreator, followers: Number(e.target.value) })}
                  className="w-full rounded-lg px-2.5 py-2 bg-zinc-50 dark:bg-[#0b0b0e] border border-zinc-300 dark:border-zinc-800 text-zinc-900 dark:text-zinc-100 font-mono"
                />
              </div>
              <div>
                <label className="text-[11px] text-zinc-500 block mb-1">Avg Views</label>
                <input
                  type="number"
                  min={0}
                  value={newCreator.avg_views}
                  onChange={(e) => setNewCreator({ ...newCreator, avg_views: Number(e.target.value) })}
                  className="w-full rounded-lg px-2.5 py-2 bg-zinc-50 dark:bg-[#0b0b0e] border border-zinc-300 dark:border-zinc-800 text-zinc-900 dark:text-zinc-100 font-mono"
                />
              </div>
              <div>
                <label className="text-[11px] text-zinc-500 block mb-1">Engagement Rate (%)</label>
                <input
                  type="number"
                  min={0}
                  max={100}
                  step="0.1"
                  value={newCreator.engagement_rate}
                  onChange={(e) => setNewCreator({ ...newCreator, engagement_rate: Number(e.target.value) })}
                  className="w-full rounded-lg px-2.5 py-2 bg-zinc-50 dark:bg-[#0b0b0e] border border-zinc-300 dark:border-zinc-800 text-zinc-900 dark:text-zinc-100 font-mono"
                />
              </div>
              <div>
                <label className="text-[11px] text-zinc-500 block mb-1">Email (optional)</label>
                <input
                  type="email"
                  value={newCreator.email}
                  onChange={(e) => setNewCreator({ ...newCreator, email: e.target.value })}
                  placeholder="creator@domain.com"
                  className="w-full rounded-lg px-2.5 py-2 bg-zinc-50 dark:bg-[#0b0b0e] border border-zinc-300 dark:border-zinc-800 text-zinc-900 dark:text-zinc-100 font-mono"
                />
              </div>
            </div>

            <div className="text-xs space-y-2">
              <div>
                <label className="text-[11px] text-zinc-500 block mb-1">Bio</label>
                <textarea
                  rows={2}
                  value={newCreator.bio}
                  onChange={(e) => setNewCreator({ ...newCreator, bio: e.target.value })}
                  placeholder="Creator bio text (used for keyword fit & contact extraction)..."
                  className="w-full rounded-lg px-2.5 py-2 bg-zinc-50 dark:bg-[#0b0b0e] border border-zinc-300 dark:border-zinc-800 text-zinc-900 dark:text-zinc-100"
                />
              </div>
            </div>

            <div className="flex justify-end gap-2 pt-2 border-t border-zinc-200 dark:border-zinc-800">
              <button
                type="button"
                onClick={() => setShowAddModal(false)}
                className="px-3 py-1.5 rounded-lg text-xs text-zinc-600 dark:text-zinc-400 hover:bg-zinc-100 dark:hover:bg-zinc-800"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={addSaving}
                className="px-3.5 py-1.5 rounded-lg text-xs font-semibold bg-emerald-600 hover:bg-emerald-500 text-white disabled:opacity-50"
              >
                {addSaving ? "Adding..." : "Add Creator"}
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
};
