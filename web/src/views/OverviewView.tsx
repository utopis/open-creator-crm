import React, { useCallback, useEffect, useState } from "react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  AlertCircle,
  ArrowUpRight,
  CheckCircle2,
  DollarSign,
  Download,
  MailCheck,
  PackageCheck,
  RefreshCw,
  TrendingUp,
  Users,
} from "lucide-react";
import { api, fmtCompact, fmtCurrency } from "../api";
import type { StatsResponse } from "../types";
import { PlatformBadge, ScorePill } from "../components/Badges";

interface Props {
  onSelectCreator: (id: number) => void;
  onNavigate: (tab: string) => void;
  refreshTick: number;
  dark: boolean;
  mode: "demo" | "live";
}

export const OverviewView: React.FC<Props> = ({
  onSelectCreator,
  onNavigate,
  refreshTick,
  dark,
  mode,
}) => {
  const [stats, setStats] = useState<StatsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.stats();
      setStats(data);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load, refreshTick]);

  if (loading && !stats) {
    return (
      <div className="rounded-xl p-10 bg-white dark:bg-[#111114] border border-zinc-200 dark:border-zinc-800/80 text-center text-sm text-zinc-500">
        Loading creator pipeline analytics...
      </div>
    );
  }

  if (error && !stats) {
    return (
      <div className="rounded-xl p-6 bg-red-500/10 border border-red-500/30 text-sm text-red-700 dark:text-red-300 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <AlertCircle className="w-4 h-4 shrink-0" />
          <span>Failed to load pipeline analytics: {error}</span>
        </div>
        <button
          onClick={load}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-red-600 hover:bg-red-500 text-white"
        >
          <RefreshCw className="w-3.5 h-3.5" /> Retry
        </button>
      </div>
    );
  }

  if (!stats) return null;

  const { kpis } = stats;

  const tooltipStyle = dark
    ? {
        backgroundColor: "#111114",
        borderColor: "#27272e",
        borderRadius: 8,
        fontSize: 12,
        color: "#f4f4f5",
      }
    : {
        backgroundColor: "#ffffff",
        borderColor: "#e4e4e7",
        borderRadius: 8,
        fontSize: 12,
        color: "#18181b",
      };
  const gridStroke = dark ? "#27272e" : "#e4e4e7";
  const axisTick = { fill: dark ? "#a1a1aa" : "#71717a", fontSize: 11 };

  const kpiCards = [
    {
      label: "Creators Found",
      value: kpis.creators_found.toLocaleString(),
      sub: `Avg Fit Score ${kpis.avg_score}/100`,
      icon: Users,
    },
    {
      label: "Verified Emails",
      value: kpis.verified_emails.toLocaleString(),
      sub: `${kpis.total_with_email} total emails extracted`,
      icon: MailCheck,
    },
    {
      label: "Reply Rate",
      value: `${kpis.reply_rate}%`,
      sub: `${kpis.replied} replied / ${kpis.contacted} contacted`,
      icon: CheckCircle2,
    },
    {
      label: "Seeded / Posted",
      value: `${kpis.seeded} / ${kpis.posted}`,
      sub: `${kpis.pending_seeding_approvals} draft orders pending approval`,
      icon: PackageCheck,
    },
    {
      label: "Attributed Revenue",
      value: fmtCurrency(kpis.attributed_revenue),
      sub: `${kpis.attributed_orders.toLocaleString()} orders · ${fmtCompact(kpis.attributed_views)} views`,
      icon: DollarSign,
      highlight: true,
    },
    {
      label: "Seeding ROI",
      value: `${kpis.roi_multiple.toFixed(1)}x`,
      sub: `${fmtCurrency(kpis.total_seeding_cost)} product COGS + shipping`,
      icon: TrendingUp,
      highlight: true,
    },
  ];

  return (
    <div className="space-y-6">
      {/* Header row */}
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-zinc-900 dark:text-zinc-100">
            Seeding Pipeline Overview
          </h1>
          <p className="text-xs text-zinc-500 mt-0.5">
            {mode === "demo"
              ? "Showing fictional demo dataset (Solmere Studio sample brand) — connect your own keys in Settings to run live."
              : "Live creator discovery, contact verification, and seeding attribution overview."}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button
            onClick={() => onNavigate("creators")}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-emerald-600 hover:bg-emerald-500 text-white transition-colors"
          >
            Discover Creators <ArrowUpRight className="w-3.5 h-3.5" />
          </button>
          <a
            href="/api/creators?stage=posted&format=csv"
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-zinc-100 dark:bg-zinc-900 hover:bg-zinc-200 dark:hover:bg-zinc-800 border border-zinc-300 dark:border-zinc-800 text-zinc-800 dark:text-zinc-200"
          >
            <Download className="w-3.5 h-3.5" /> Export Posted CSV
          </a>
        </div>
      </div>

      {/* KPI Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 xl:grid-cols-6 gap-3">
        {kpiCards.map((card) => {
          const Icon = card.icon;
          return (
            <div
              key={card.label}
              className="rounded-xl p-4 bg-white dark:bg-[#111114] border border-zinc-200 dark:border-zinc-800/80 flex flex-col justify-between"
            >
              <div className="flex items-center justify-between text-zinc-500">
                <span className="text-[11px] font-medium uppercase tracking-wider">{card.label}</span>
                <Icon className={`w-4 h-4 ${card.highlight ? "text-emerald-500" : "text-zinc-500"}`} />
              </div>
              <div
                className={`text-2xl font-semibold font-mono tracking-tight mt-2 ${
                  card.highlight ? "text-emerald-600 dark:text-emerald-400" : "text-zinc-900 dark:text-zinc-100"
                }`}
              >
                {card.value}
              </div>
              <div className="text-[11px] text-zinc-500 mt-1 truncate" title={card.sub}>
                {card.sub}
              </div>
            </div>
          );
        })}
      </div>

      {/* Charts Row */}
      <div className="grid lg:grid-cols-2 gap-4">
        {/* Pipeline Funnel */}
        <div className="rounded-xl p-5 bg-white dark:bg-[#111114] border border-zinc-200 dark:border-zinc-800/80">
          <div className="flex items-center justify-between mb-4 gap-2">
            <div>
              <h2 className="text-sm font-semibold text-zinc-900 dark:text-zinc-100">CRM Pipeline Funnel</h2>
              <p className="text-xs text-zinc-500">Creators across seeding lifecycle stages</p>
            </div>
            <button
              onClick={() => onNavigate("pipeline")}
              className="text-xs text-emerald-600 dark:text-emerald-400 hover:underline shrink-0"
            >
              Open Kanban →
            </button>
          </div>
          {kpis.creators_found === 0 ? (
            <div className="h-60 flex items-center justify-center text-xs text-zinc-500">
              No creators in pipeline yet. Run discovery or add a creator to populate funnel metrics.
            </div>
          ) : (
            <div className="h-60">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={stats.pipeline_funnel} margin={{ top: 8, right: 8, left: -16, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke={gridStroke} opacity={0.5} vertical={false} />
                  <XAxis dataKey="label" tick={axisTick} axisLine={false} tickLine={false} />
                  <YAxis tick={axisTick} axisLine={false} tickLine={false} />
                  <Tooltip contentStyle={tooltipStyle} />
                  <Bar dataKey="count" name="Creators" fill="#10b981" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        {/* Attributed Revenue & Cohort Velocity */}
        <div className="rounded-xl p-5 bg-white dark:bg-[#111114] border border-zinc-200 dark:border-zinc-800/80">
          <div className="flex items-center justify-between mb-4 gap-2">
            <div>
              <h2 className="text-sm font-semibold text-zinc-900 dark:text-zinc-100">
                Attributed Revenue by Cohort
              </h2>
              <p className="text-xs text-zinc-500">Revenue attributed to creator codes across discovery waves</p>
            </div>
            <span className="text-xs font-mono text-emerald-600 dark:text-emerald-400 shrink-0">
              {fmtCurrency(kpis.attributed_revenue)} total
            </span>
          </div>
          {stats.velocity.length === 0 ? (
            <div className="h-60 flex items-center justify-center text-xs text-zinc-500">
              No cohort history yet. Discover or add creators to track seeding revenue cohorts.
            </div>
          ) : (
            <div className="h-60">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={stats.velocity} margin={{ top: 8, right: 8, left: -8, bottom: 0 }}>
                  <defs>
                    <linearGradient id="revGrad" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#10b981" stopOpacity={0.35} />
                      <stop offset="95%" stopColor="#10b981" stopOpacity={0.02} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke={gridStroke} opacity={0.5} vertical={false} />
                  <XAxis dataKey="period" tick={axisTick} axisLine={false} tickLine={false} />
                  <YAxis
                    tick={axisTick}
                    axisLine={false}
                    tickLine={false}
                    tickFormatter={(v) => `$${(v / 1000).toFixed(0)}k`}
                  />
                  <Tooltip
                    formatter={(v: number) => [fmtCurrency(v), "Attributed Revenue"]}
                    contentStyle={tooltipStyle}
                  />
                  <Area
                    type="monotone"
                    dataKey="revenue"
                    stroke="#10b981"
                    strokeWidth={2}
                    fillOpacity={1}
                    fill="url(#revGrad)"
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>
      </div>

      {/* Platform & Niche Breakdown */}
      <div className="grid lg:grid-cols-2 gap-4">
        <div className="rounded-xl p-5 bg-white dark:bg-[#111114] border border-zinc-200 dark:border-zinc-800/80">
          <h2 className="text-sm font-semibold text-zinc-900 dark:text-zinc-100 mb-3">Platform Performance</h2>
          {stats.by_platform.length === 0 ? (
            <div className="py-8 text-center text-xs text-zinc-500">No platform data yet.</div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-xs">
                <thead>
                  <tr className="text-left text-zinc-500 border-b border-zinc-200 dark:border-zinc-800">
                    <th className="pb-2 font-medium">Platform</th>
                    <th className="pb-2 font-medium text-right">Creators</th>
                    <th className="pb-2 font-medium text-right">Verified</th>
                    <th className="pb-2 font-medium text-right">Posted</th>
                    <th className="pb-2 font-medium text-right">Avg Score</th>
                    <th className="pb-2 font-medium text-right">Attr. Revenue</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-zinc-200/70 dark:divide-zinc-800/60">
                  {stats.by_platform.map((p) => (
                    <tr key={p.platform} className="hover:bg-zinc-50 dark:hover:bg-zinc-900/40">
                      <td className="py-2.5">
                        <PlatformBadge platform={p.platform} />
                      </td>
                      <td className="py-2.5 text-right font-mono">{p.creators}</td>
                      <td className="py-2.5 text-right font-mono text-emerald-600 dark:text-emerald-400">
                        {p.verified}
                      </td>
                      <td className="py-2.5 text-right font-mono">{p.posted}</td>
                      <td className="py-2.5 text-right font-mono">{p.avg_score}</td>
                      <td className="py-2.5 text-right font-mono font-medium text-zinc-900 dark:text-zinc-100">
                        {fmtCurrency(p.revenue)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        <div className="rounded-xl p-5 bg-white dark:bg-[#111114] border border-zinc-200 dark:border-zinc-800/80">
          <h2 className="text-sm font-semibold text-zinc-900 dark:text-zinc-100 mb-3">Niche ROI Breakdown</h2>
          {stats.by_niche.length === 0 ? (
            <div className="py-8 text-center text-xs text-zinc-500">No niche data yet.</div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-xs">
                <thead>
                  <tr className="text-left text-zinc-500 border-b border-zinc-200 dark:border-zinc-800">
                    <th className="pb-2 font-medium">Niche</th>
                    <th className="pb-2 font-medium text-right">Creators</th>
                    <th className="pb-2 font-medium text-right">Avg ER</th>
                    <th className="pb-2 font-medium text-right">Avg Score</th>
                    <th className="pb-2 font-medium text-right">Attr. Revenue</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-zinc-200/70 dark:divide-zinc-800/60">
                  {stats.by_niche.map((n) => (
                    <tr key={n.niche} className="hover:bg-zinc-50 dark:hover:bg-zinc-900/40">
                      <td className="py-2.5 font-medium text-zinc-800 dark:text-zinc-200">{n.niche}</td>
                      <td className="py-2.5 text-right font-mono">{n.creators}</td>
                      <td className="py-2.5 text-right font-mono">{n.avg_er}%</td>
                      <td className="py-2.5 text-right font-mono">{n.avg_score}</td>
                      <td className="py-2.5 text-right font-mono font-medium text-emerald-600 dark:text-emerald-400">
                        {fmtCurrency(n.revenue)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>

      {/* Top Posted Creators Table */}
      <div className="rounded-xl bg-white dark:bg-[#111114] border border-zinc-200 dark:border-zinc-800/80 overflow-hidden">
        <div className="px-5 py-4 border-b border-zinc-200 dark:border-zinc-800/80 flex items-center justify-between gap-2">
          <div>
            <h2 className="text-sm font-semibold text-zinc-900 dark:text-zinc-100">
              Top Posted Seeding Winners
            </h2>
            <p className="text-xs text-zinc-500">Attributed organic views, discount codes, and revenue</p>
          </div>
          <a
            href="/api/creators?stage=posted&format=csv"
            className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-xs font-medium bg-zinc-100 dark:bg-zinc-900 hover:bg-zinc-200 dark:hover:bg-zinc-800 border border-zinc-300 dark:border-zinc-800 text-zinc-700 dark:text-zinc-300 shrink-0"
          >
            <Download className="w-3.5 h-3.5" /> CSV
          </a>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead>
              <tr className="text-left text-zinc-500 border-b border-zinc-200 dark:border-zinc-800 bg-zinc-50/70 dark:bg-[#0e0e11]">
                <th className="px-4 py-2.5 font-medium">Creator</th>
                <th className="px-4 py-2.5 font-medium">Platform</th>
                <th className="px-4 py-2.5 font-medium">Code</th>
                <th className="px-4 py-2.5 font-medium text-right">Post Views</th>
                <th className="px-4 py-2.5 font-medium text-right">Orders</th>
                <th className="px-4 py-2.5 font-medium text-right">Revenue</th>
                <th className="px-4 py-2.5 font-medium text-right">COGS</th>
                <th className="px-4 py-2.5 font-medium">Fit Score</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-zinc-200/70 dark:divide-zinc-800/60">
              {stats.top_posted.length === 0 ? (
                <tr>
                  <td colSpan={8} className="px-4 py-10 text-center text-zinc-500">
                    No posted creators yet. Move creators to the <strong>Posted</strong> stage in Pipeline &amp; Seeding
                    to track attributed orders and ROI here.
                  </td>
                </tr>
              ) : (
                stats.top_posted.map((c) => (
                  <tr
                    key={c.id}
                    onClick={() => onSelectCreator(c.id)}
                    className="cursor-pointer hover:bg-zinc-50 dark:hover:bg-zinc-900/50 transition-colors"
                  >
                    <td className="px-4 py-3">
                      <div className="font-medium text-zinc-900 dark:text-zinc-100">{c.display_name}</div>
                      <div className="text-[11px] text-zinc-500">@{c.handle}</div>
                    </td>
                    <td className="px-4 py-3">
                      <PlatformBadge platform={c.platform} />
                    </td>
                    <td className="px-4 py-3 font-mono text-emerald-600 dark:text-emerald-400">
                      {c.discount_code || "—"}
                    </td>
                    <td className="px-4 py-3 text-right font-mono">{fmtCompact(c.attributed_views)}</td>
                    <td className="px-4 py-3 text-right font-mono">{c.attributed_orders}</td>
                    <td className="px-4 py-3 text-right font-mono font-semibold text-emerald-600 dark:text-emerald-400">
                      {fmtCurrency(c.attributed_revenue)}
                    </td>
                    <td className="px-4 py-3 text-right font-mono text-zinc-500">{fmtCurrency(c.seeding_cost)}</td>
                    <td className="px-4 py-3">
                      <ScorePill score={c.score} />
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
