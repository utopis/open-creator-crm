import React from "react";
import type { EmailStatus, Platform, Stage } from "../types";

export const PLATFORM_LABELS: Record<Platform, string> = {
  tiktok: "TikTok",
  instagram: "Instagram",
  youtube: "YouTube",
};

export const STAGE_LABELS: Record<Stage, string> = {
  found: "Found",
  contacted: "Contacted",
  replied: "Replied",
  agreed: "Agreed",
  seeded: "Seeded",
  posted: "Posted",
};

export const PlatformBadge: React.FC<{ platform: Platform }> = ({ platform }) => {
  const styles: Record<Platform, string> = {
    tiktok: "bg-zinc-800 text-zinc-200 border-zinc-700 dark:bg-zinc-800/80 dark:text-zinc-200 dark:border-zinc-700",
    instagram: "bg-pink-500/10 text-pink-600 border-pink-500/25 dark:text-pink-300",
    youtube: "bg-red-500/10 text-red-600 border-red-500/25 dark:text-red-300",
  };
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded-md text-[11px] font-medium border ${styles[platform]}`}>
      {PLATFORM_LABELS[platform]}
    </span>
  );
};

export const StageBadge: React.FC<{ stage: Stage }> = ({ stage }) => {
  const styles: Record<Stage, string> = {
    found: "bg-zinc-500/10 text-zinc-600 border-zinc-500/20 dark:text-zinc-400",
    contacted: "bg-sky-500/10 text-sky-600 border-sky-500/25 dark:text-sky-300",
    replied: "bg-violet-500/10 text-violet-600 border-violet-500/25 dark:text-violet-300",
    agreed: "bg-amber-500/10 text-amber-700 border-amber-500/25 dark:text-amber-300",
    seeded: "bg-teal-500/10 text-teal-700 border-teal-500/25 dark:text-teal-300",
    posted: "bg-emerald-500/15 text-emerald-700 border-emerald-500/30 dark:text-emerald-300",
  };
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded-md text-[11px] font-medium border ${styles[stage]}`}>
      {STAGE_LABELS[stage]}
    </span>
  );
};

export const EmailStatusBadge: React.FC<{ status: EmailStatus }> = ({ status }) => {
  const styles: Record<EmailStatus, string> = {
    safe: "bg-emerald-500/15 text-emerald-700 border-emerald-500/30 dark:text-emerald-300",
    risky: "bg-amber-500/15 text-amber-700 border-amber-500/30 dark:text-amber-300",
    invalid: "bg-red-500/15 text-red-700 border-red-500/30 dark:text-red-300",
    unknown: "bg-zinc-500/10 text-zinc-600 border-zinc-500/20 dark:text-zinc-400",
  };
  return (
    <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[11px] font-medium border capitalize ${styles[status]}`}>
      <span
        className={`w-1.5 h-1.5 rounded-full ${
          status === "safe"
            ? "bg-emerald-400"
            : status === "risky"
            ? "bg-amber-400"
            : status === "invalid"
            ? "bg-red-400"
            : "bg-zinc-400"
        }`}
      />
      {status}
    </span>
  );
};

export const ScorePill: React.FC<{ score: number }> = ({ score }) => {
  const color =
    score >= 80
      ? "text-emerald-600 dark:text-emerald-400"
      : score >= 65
      ? "text-teal-600 dark:text-teal-300"
      : score >= 50
      ? "text-amber-600 dark:text-amber-300"
      : "text-zinc-500 dark:text-zinc-400";
  const bar =
    score >= 80
      ? "bg-emerald-500"
      : score >= 65
      ? "bg-teal-400"
      : score >= 50
      ? "bg-amber-400"
      : "bg-zinc-500";
  return (
    <div className="flex items-center gap-2 min-w-[78px]">
      <span className={`font-mono text-xs font-semibold tabular-nums ${color}`}>{score.toFixed(0)}</span>
      <div className="flex-1 h-1.5 rounded-full bg-zinc-200 dark:bg-zinc-800 overflow-hidden">
        <div className={`h-full rounded-full ${bar}`} style={{ width: `${Math.min(100, Math.max(4, score))}%` }} />
      </div>
    </div>
  );
};
