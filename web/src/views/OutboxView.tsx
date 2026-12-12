import React, { useCallback, useEffect, useMemo, useState } from "react";
import { AlertCircle, Download, Mail, MessageSquareReply, RefreshCw, Search, ShieldCheck, X } from "lucide-react";
import { api, fmtDate } from "../api";
import type { OutboxMessage } from "../types";

interface Props {
  onSelectCreator: (id: number) => void;
  onDataChanged: () => void;
  refreshTick: number;
}

const STATUS_TABS = [
  "all",
  "dry_run",
  "sent",
  "replied",
  "queued",
  "queued_cap_reached",
  "stopped_on_reply",
  "stopped_unsubscribed",
];

export const OutboxView: React.FC<Props> = ({ onSelectCreator, onDataChanged, refreshTick }) => {
  const [messages, setMessages] = useState<OutboxMessage[]>([]);
  const [counts, setCounts] = useState<Record<string, number>>({});
  const [statusFilter, setStatusFilter] = useState("all");
  const [search, setSearch] = useState("");
  const [selectedMsg, setSelectedMsg] = useState<OutboxMessage | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [busyMsgId, setBusyMsgId] = useState<number | null>(null);
  const [toast, setToast] = useState<{ kind: "ok" | "error"; text: string } | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setLoadError(null);
    try {
      const res = await api.outbox({
        status: statusFilter,
        search: search || undefined,
        limit: 150,
      });
      setMessages(res.messages);
      setCounts(res.status_counts);
    } catch (e) {
      setLoadError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  }, [statusFilter, search]);

  useEffect(() => {
    load();
  }, [load, refreshTick]);

  useEffect(() => {
    if (!selectedMsg) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setSelectedMsg(null);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [selectedMsg]);

  const handleSimulateReply = async (msg: OutboxMessage) => {
    setBusyMsgId(msg.id);
    setToast(null);
    try {
      const res = await api.simulateReply(msg.id);
      setToast({
        kind: "ok",
        text: `Reply recorded for @${msg.handle} — auto-stopped ${res.stopped_followups} scheduled follow-up step(s) and advanced stage to Replied.`,
      });
      await load();
      onDataChanged();
    } catch (e) {
      setToast({
        kind: "error",
        text: `Failed to simulate reply: ${e instanceof Error ? e.message : String(e)}`,
      });
    } finally {
      setBusyMsgId(null);
    }
  };

  const csvUrl = useMemo(() => {
    const qs = new URLSearchParams({ format: "csv" });
    if (statusFilter !== "all") qs.set("status", statusFilter);
    if (search.trim()) qs.set("search", search.trim());
    return `/api/outbox?${qs.toString()}`;
  }, [statusFilter, search]);

  const statusPill = (status: string) => {
    const map: Record<string, string> = {
      dry_run: "bg-sky-500/15 text-sky-700 dark:text-sky-300 border-sky-500/30",
      sent: "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border-emerald-500/30",
      replied: "bg-violet-500/15 text-violet-700 dark:text-violet-300 border-violet-500/30",
      queued: "bg-amber-500/15 text-amber-700 dark:text-amber-300 border-amber-500/30",
      queued_cap_reached: "bg-amber-500/15 text-amber-700 dark:text-amber-300 border-amber-500/30",
      stopped_on_reply: "bg-zinc-500/10 text-zinc-600 dark:text-zinc-400 border-zinc-500/25",
      stopped_unsubscribed: "bg-red-500/10 text-red-600 dark:text-red-400 border-red-500/25",
    };
    return (
      <span
        className={`inline-flex px-2 py-0.5 rounded-md text-[11px] font-medium border ${
          map[status] || "bg-zinc-500/10 text-zinc-500 border-zinc-500/25"
        }`}
      >
        {status.replace(/_/g, " ")}
      </span>
    );
  };

  return (
    <div className="space-y-4">
      <div className="px-4 py-3 rounded-xl bg-emerald-500/10 border border-emerald-500/25 text-xs text-emerald-800 dark:text-emerald-300 flex items-center gap-2">
        <ShieldCheck className="w-4 h-4 shrink-0" />
        <span>
          <strong>Safe Dry-Run Outbox Active:</strong> In demo mode (or whenever Postal is unconfigured), outreach
          emails are logged locally here with full CAN-SPAM footers and never transmitted externally.
        </span>
      </div>

      {toast && (
        <div
          className={`text-xs px-3.5 py-2 rounded-lg border ${
            toast.kind === "error"
              ? "bg-red-500/10 border-red-500/30 text-red-700 dark:text-red-300"
              : "bg-violet-500/10 border-violet-500/30 text-violet-700 dark:text-violet-300"
          }`}
        >
          {toast.text}
        </div>
      )}

      {/* Filters */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-1.5">
          {STATUS_TABS.map((st) => (
            <button
              key={st}
              onClick={() => setStatusFilter(st)}
              className={`px-2.5 py-1.5 rounded-lg text-xs font-medium border transition-colors ${
                statusFilter === st
                  ? "bg-emerald-600 text-white border-emerald-500"
                  : "bg-white dark:bg-[#111114] text-zinc-600 dark:text-zinc-400 border-zinc-200 dark:border-zinc-800"
              }`}
            >
              {st === "all" ? "All" : st.replace(/_/g, " ")}
              {st !== "all" && counts[st] ? ` (${counts[st]})` : ""}
            </button>
          ))}
        </div>

        <div className="flex flex-wrap items-center gap-2 w-full sm:w-auto">
          <div className="relative flex-1 sm:flex-initial">
            <Search className="w-3.5 h-3.5 text-zinc-500 absolute left-2.5 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search recipient or subject..."
              className="w-full sm:w-56 text-xs rounded-lg pl-8 pr-3 py-1.5 bg-white dark:bg-[#111114] border border-zinc-300 dark:border-zinc-800 text-zinc-900 dark:text-zinc-100 focus:outline-none focus:border-emerald-500"
            />
          </div>
          <a
            href={csvUrl}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-zinc-100 dark:bg-zinc-900 hover:bg-zinc-200 dark:hover:bg-zinc-800 border border-zinc-300 dark:border-zinc-800 text-zinc-800 dark:text-zinc-200"
          >
            <Download className="w-3.5 h-3.5" /> Export CSV
          </a>
        </div>
      </div>

      {loadError && (
        <div className="rounded-xl p-4 bg-red-500/10 border border-red-500/30 text-xs text-red-700 dark:text-red-300 flex items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <AlertCircle className="w-4 h-4 shrink-0" />
            <span>Failed to load outbox messages: {loadError}</span>
          </div>
          <button
            onClick={load}
            className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-red-600 hover:bg-red-500 text-white font-medium"
          >
            <RefreshCw className="w-3.5 h-3.5" /> Retry
          </button>
        </div>
      )}

      {/* Outbox Table */}
      <div className="rounded-xl bg-white dark:bg-[#111114] border border-zinc-200 dark:border-zinc-800/80 overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead>
              <tr className="text-left text-zinc-500 border-b border-zinc-200 dark:border-zinc-800 bg-zinc-50/70 dark:bg-[#0e0e11]">
                <th className="px-4 py-2.5 font-medium">Creator</th>
                <th className="px-4 py-2.5 font-medium">Sequence / Step</th>
                <th className="px-4 py-2.5 font-medium">Subject</th>
                <th className="px-4 py-2.5 font-medium">Status</th>
                <th className="px-4 py-2.5 font-medium">Scheduled / Sent</th>
                <th className="px-4 py-2.5 font-medium text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-zinc-200/70 dark:divide-zinc-800/60">
              {loading ? (
                <tr>
                  <td colSpan={6} className="px-4 py-10 text-center text-zinc-500">
                    Loading outbox messages...
                  </td>
                </tr>
              ) : messages.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-4 py-10 text-center text-zinc-500">
                    No outbox messages match this filter. Enroll verified creators in a sequence to populate the outbox.
                  </td>
                </tr>
              ) : (
                messages.map((m) => (
                  <tr key={m.id} className="hover:bg-zinc-50 dark:hover:bg-zinc-900/40">
                    <td className="px-4 py-2.5 cursor-pointer" onClick={() => onSelectCreator(m.creator_id)}>
                      <div className="font-medium text-zinc-900 dark:text-zinc-100">{m.display_name}</div>
                      <div className="text-[11px] font-mono text-zinc-500">{m.to_email}</div>
                    </td>
                    <td className="px-4 py-2.5">
                      <div className="text-zinc-800 dark:text-zinc-200 truncate max-w-[180px]">{m.sequence_name}</div>
                      <div className="text-[11px] font-mono text-zinc-500">Step {m.step_number}</div>
                    </td>
                    <td
                      className="px-4 py-2.5 cursor-pointer max-w-xs"
                      onClick={() => setSelectedMsg(m)}
                    >
                      <div className="font-medium text-zinc-900 dark:text-zinc-100 truncate">{m.subject}</div>
                      {m.reply_snippet && (
                        <div className="text-[11px] text-violet-600 dark:text-violet-400 truncate mt-0.5">
                          Reply: &quot;{m.reply_snippet}&quot;
                        </div>
                      )}
                    </td>
                    <td className="px-4 py-2.5">{statusPill(m.status)}</td>
                    <td className="px-4 py-2.5 font-mono text-[11px] text-zinc-500">
                      {fmtDate(m.sent_at || m.scheduled_for)}
                    </td>
                    <td className="px-4 py-2.5 text-right">
                      <div className="inline-flex items-center gap-1.5">
                        <button
                          onClick={() => setSelectedMsg(m)}
                          className="inline-flex items-center gap-1 px-2 py-1 rounded bg-zinc-100 dark:bg-zinc-900 hover:bg-zinc-200 dark:hover:bg-zinc-800 border border-zinc-300 dark:border-zinc-700 text-zinc-800 dark:text-zinc-200 text-[11px]"
                        >
                          <Mail className="w-3 h-3" /> View
                        </button>
                        {(m.status === "dry_run" || m.status === "sent") && (
                          <button
                            disabled={busyMsgId === m.id}
                            onClick={() => handleSimulateReply(m)}
                            className="inline-flex items-center gap-1 px-2 py-1 rounded bg-violet-500/15 hover:bg-violet-500/25 text-violet-700 dark:text-violet-300 text-[11px] font-medium disabled:opacity-50"
                            title="Simulate creator reply & auto-stop follow-up steps"
                          >
                            <MessageSquareReply className="w-3 h-3" /> Sim Reply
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

      {/* Email Inspector Modal */}
      {selectedMsg && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4"
          onClick={() => setSelectedMsg(null)}
          role="dialog"
          aria-modal="true"
        >
          <div
            className="w-full max-w-xl rounded-xl bg-white dark:bg-[#111114] border border-zinc-200 dark:border-zinc-800 p-5 space-y-4 shadow-2xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-start justify-between gap-3">
              <div className="min-w-0">
                <h3 className="text-sm font-semibold text-zinc-900 dark:text-zinc-100">{selectedMsg.subject}</h3>
                <div className="text-xs font-mono text-zinc-500 mt-1 break-all">
                  To: {selectedMsg.to_email} · Provider: {selectedMsg.provider}
                </div>
              </div>
              <button
                onClick={() => setSelectedMsg(null)}
                aria-label="Close modal"
                className="p-1.5 rounded-lg text-zinc-500 hover:bg-zinc-100 dark:hover:bg-zinc-800 shrink-0"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
            <pre className="whitespace-pre-wrap break-words font-sans text-xs leading-relaxed p-4 rounded-lg bg-zinc-50 dark:bg-[#0b0b0e] border border-zinc-200 dark:border-zinc-800 text-zinc-800 dark:text-zinc-200 max-h-[60vh] overflow-y-auto">
              {selectedMsg.body_text}
            </pre>
          </div>
        </div>
      )}
    </div>
  );
};
