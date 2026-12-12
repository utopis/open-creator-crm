import React, { useCallback, useEffect, useState } from "react";
import {
  AlertCircle,
  AlertTriangle,
  CheckCircle2,
  ExternalLink,
  KeyRound,
  RefreshCw,
  RotateCcw,
  Save,
  ShieldCheck,
} from "lucide-react";
import { api } from "../api";
import type { SettingsResponse } from "../types";

interface Props {
  onSettingsUpdated: () => void;
  refreshTick: number;
}

const GROUP_TITLES: Record<string, string> = {
  discovery: "Discovery Platforms (YouTube, TikTok, Instagram)",
  verification: "Email Verification (Reacher)",
  scoring: "Brand Safety & Niche Classifier (Ollama LLM)",
  crm: "Krayin Open-Source CRM Sync",
  outreach: "Postal Self-Hosted Mail Server",
  compliance: "CAN-SPAM Sender Identity & Outreach Defaults",
};

export const SettingsView: React.FC<Props> = ({ onSettingsUpdated, refreshTick }) => {
  const [data, setData] = useState<SettingsResponse | null>(null);
  const [formValues, setFormValues] = useState<Record<string, string>>({});
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [resetting, setResetting] = useState(false);
  const [confirmReset, setConfirmReset] = useState(false);
  const [toast, setToast] = useState<{ kind: "ok" | "error"; text: string } | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setLoadError(null);
    try {
      const res = await api.settings();
      setData(res);
      const initial: Record<string, string> = {};
      res.env_entries.forEach((e) => {
        initial[e.key] = e.masked_value;
      });
      setFormValues(initial);
    } catch (e) {
      setLoadError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load, refreshTick]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setToast(null);
    try {
      const res = await api.saveSettings(formValues);
      setToast({
        kind: "ok",
        text:
          res.saved_keys.length > 0
            ? `Saved ${res.saved_keys.length} key(s) to local .env (${res.saved_keys.join(", ")}). Active mode: ${res.mode.toUpperCase()}.`
            : "No modified keys to save (untouched masked secrets were preserved).",
      });
      await load();
      onSettingsUpdated();
    } catch (err) {
      setToast({
        kind: "error",
        text: `Failed to save settings: ${err instanceof Error ? err.message : String(err)}`,
      });
    } finally {
      setSaving(false);
    }
  };

  const handleResetDemo = async () => {
    setResetting(true);
    setToast(null);
    try {
      await api.resetDemo();
      setConfirmReset(false);
      setToast({
        kind: "ok",
        text: "Demo dataset reset to 250 fresh fictional creators (Solmere Studio sample dataset).",
      });
      onSettingsUpdated();
    } catch (err) {
      setToast({
        kind: "error",
        text: `Reset failed: ${err instanceof Error ? err.message : String(err)}`,
      });
    } finally {
      setResetting(false);
    }
  };

  if (loading && !data) {
    return (
      <div className="rounded-xl p-10 bg-white dark:bg-[#111114] border border-zinc-200 dark:border-zinc-800/80 text-center text-sm text-zinc-500">
        Loading integration settings...
      </div>
    );
  }

  if (loadError && !data) {
    return (
      <div className="rounded-xl p-6 bg-red-500/10 border border-red-500/30 text-sm text-red-700 dark:text-red-300 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <AlertCircle className="w-4 h-4 shrink-0" />
          <span>Failed to load settings: {loadError}</span>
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

  if (!data) return null;

  const groups = Object.keys(GROUP_TITLES);
  const webhookUrl = `${window.location.origin}/api/webhooks/krayin`;

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-zinc-900 dark:text-zinc-100">
            Settings &amp; Integrations
          </h1>
          <p className="text-xs text-zinc-500 mt-0.5">
            Connect upstream open-source services via local <code>.env</code> — secrets are masked on read and never
            hardcoded.
          </p>
        </div>

        {!confirmReset ? (
          <button
            disabled={resetting}
            onClick={() => setConfirmReset(true)}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-zinc-100 dark:bg-zinc-900 hover:bg-zinc-200 dark:hover:bg-zinc-800 border border-zinc-300 dark:border-zinc-800 text-zinc-800 dark:text-zinc-200"
          >
            <RotateCcw className="w-3.5 h-3.5" />
            Reset Demo Data (250 Fictional Creators)
          </button>
        ) : (
          <div className="flex items-center gap-2">
            <span className="text-xs text-amber-700 dark:text-amber-300">Overwrite current DB?</span>
            <button
              onClick={() => setConfirmReset(false)}
              className="px-2.5 py-1.5 rounded-lg text-xs text-zinc-600 dark:text-zinc-400 hover:bg-zinc-200 dark:hover:bg-zinc-800"
            >
              Cancel
            </button>
            <button
              disabled={resetting}
              onClick={handleResetDemo}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold bg-amber-600 hover:bg-amber-500 text-white disabled:opacity-50"
            >
              <RotateCcw className="w-3.5 h-3.5" />
              {resetting ? "Resetting..." : "Confirm Reset"}
            </button>
          </div>
        )}
      </div>

      {toast && (
        <div
          className={`px-4 py-2.5 rounded-xl border text-xs flex items-center gap-2 ${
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

      {/* Integration Status Cards */}
      <div className="grid md:grid-cols-2 xl:grid-cols-3 gap-3">
        {data.integrations.map((intg) => (
          <div
            key={intg.id}
            className="rounded-xl p-4 bg-white dark:bg-[#111114] border border-zinc-200 dark:border-zinc-800/80 space-y-2.5"
          >
            <div className="flex items-start justify-between gap-2">
              <div className="min-w-0">
                <div className="text-xs font-semibold text-zinc-900 dark:text-zinc-100">{intg.name}</div>
                <a
                  href={`https://github.com/${intg.repo}`}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1 text-[11px] font-mono text-zinc-500 hover:text-emerald-500 break-all"
                >
                  {intg.repo} <ExternalLink className="w-3 h-3 shrink-0" />
                </a>
              </div>
              <span
                className={`px-2 py-0.5 rounded-md text-[10px] font-medium border uppercase tracking-wider shrink-0 ${
                  intg.mode === "live"
                    ? "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border-emerald-500/30"
                    : "bg-zinc-500/10 text-zinc-600 dark:text-zinc-400 border-zinc-500/20"
                }`}
              >
                {intg.mode.replace(/_/g, " ")}
              </span>
            </div>
            <p className="text-[11px] text-zinc-600 dark:text-zinc-400 leading-relaxed">{intg.notes}</p>
            <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-zinc-200/70 dark:border-zinc-800/70 text-[10px] text-zinc-500">
              <span>{intg.license}</span>
              <span className="font-mono break-all">{intg.env_keys.join(", ")}</span>
            </div>
          </div>
        ))}
      </div>

      {/* Env Form */}
      <form onSubmit={handleSave} className="space-y-4">
        {groups.map((grp) => {
          const entries = data.env_entries.filter((e) => e.group === grp);
          if (entries.length === 0) return null;
          return (
            <div
              key={grp}
              className="rounded-xl p-4 sm:p-5 bg-white dark:bg-[#111114] border border-zinc-200 dark:border-zinc-800/80 space-y-4"
            >
              <div className="flex items-center gap-2 border-b border-zinc-200 dark:border-zinc-800/80 pb-2.5">
                <KeyRound className="w-4 h-4 text-emerald-500 shrink-0" />
                <h2 className="text-sm font-semibold text-zinc-900 dark:text-zinc-100">{GROUP_TITLES[grp]}</h2>
              </div>

              <div className="grid md:grid-cols-2 gap-4">
                {entries.map((entry) => (
                  <div key={entry.key} className="space-y-1">
                    <div className="flex flex-wrap items-center justify-between gap-1">
                      <label className="text-xs font-medium text-zinc-800 dark:text-zinc-200">{entry.label}</label>
                      <span className="text-[10px] font-mono text-zinc-500">{entry.key}</span>
                    </div>
                    <input
                      type="text"
                      value={formValues[entry.key] ?? ""}
                      onChange={(e) => setFormValues({ ...formValues, [entry.key]: e.target.value })}
                      placeholder={entry.placeholder}
                      className="w-full text-xs font-mono rounded-lg px-3 py-2 bg-zinc-50 dark:bg-[#0b0b0e] border border-zinc-300 dark:border-zinc-800 text-zinc-900 dark:text-zinc-100 focus:outline-none focus:border-emerald-500"
                    />
                    <p className="text-[11px] text-zinc-500 leading-snug">{entry.help}</p>
                  </div>
                ))}
              </div>
            </div>
          );
        })}

        <div className="flex justify-end">
          <button
            type="submit"
            disabled={saving}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg text-xs font-semibold bg-emerald-600 hover:bg-emerald-500 text-white disabled:opacity-50"
          >
            <Save className="w-4 h-4" />
            {saving ? "Saving to .env..." : "Save Configuration to Local .env"}
          </button>
        </div>
      </form>

      {/* Compliance & Honest Limits */}
      <div className="grid lg:grid-cols-2 gap-4">
        <div className="rounded-xl p-5 bg-white dark:bg-[#111114] border border-zinc-200 dark:border-zinc-800/80 space-y-3">
          <div className="flex items-center gap-2">
            <ShieldCheck className="w-4 h-4 text-emerald-500" />
            <h2 className="text-sm font-semibold text-zinc-900 dark:text-zinc-100">
              CAN-SPAM, GDPR &amp; Privacy Compliance
            </h2>
          </div>
          <ul className="space-y-1.5 text-xs text-zinc-600 dark:text-zinc-400 list-disc pl-4">
            {data.compliance.can_spam_required_fields.map((line, i) => (
              <li key={i}>{line}</li>
            ))}
          </ul>
          <p className="text-xs text-zinc-600 dark:text-zinc-400 pt-2 border-t border-zinc-200 dark:border-zinc-800">
            {data.compliance.gdpr_and_privacy}
          </p>
        </div>

        <div className="rounded-xl p-5 bg-white dark:bg-[#111114] border border-zinc-200 dark:border-zinc-800/80 space-y-3">
          <div className="flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 text-amber-500" />
            <h2 className="text-sm font-semibold text-zinc-900 dark:text-zinc-100">
              Honest Limits &amp; Webhook Endpoint
            </h2>
          </div>
          <ul className="space-y-1.5 text-xs text-zinc-600 dark:text-zinc-400 list-disc pl-4">
            {data.compliance.scraping_limits.map((line, i) => (
              <li key={i}>{line}</li>
            ))}
          </ul>
          <div className="pt-2 border-t border-zinc-200 dark:border-zinc-800">
            <div className="text-[11px] text-zinc-500 mb-1">Krayin CRM Stage Webhook (POST):</div>
            <code className="block text-[11px] font-mono px-2.5 py-1.5 rounded bg-zinc-100 dark:bg-[#0b0b0e] border border-zinc-200 dark:border-zinc-800 text-emerald-600 dark:text-emerald-400 break-all">
              {webhookUrl}
            </code>
          </div>
        </div>
      </div>
    </div>
  );
};
