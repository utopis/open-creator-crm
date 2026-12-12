import React, { useCallback, useEffect, useState } from "react";
import { AlertCircle, Eye, MailPlus, Plus, RefreshCw, Save, ShieldCheck, Trash2 } from "lucide-react";
import { api } from "../api";
import type { Creator, Sequence, SequenceStep } from "../types";

const VARIABLES = ["{first_name}", "{handle}", "{recent_video}", "{product}"];

interface Props {
  onDataChanged: () => void;
  refreshTick: number;
}

export const SequencesView: React.FC<Props> = ({ onDataChanged, refreshTick }) => {
  const [sequences, setSequences] = useState<Sequence[]>([]);
  const [activeId, setActiveId] = useState<number | null>(null);
  const [draft, setDraft] = useState<Sequence | null>(null);
  const [sampleCreators, setSampleCreators] = useState<Creator[]>([]);
  const [previewCreatorId, setPreviewCreatorId] = useState<number | undefined>(undefined);
  const [previewStep, setPreviewStep] = useState(1);
  const [preview, setPreview] = useState<{
    from_email: string;
    to_email: string;
    subject: string;
    body_text: string;
    creator_handle: string;
    recent_video: string;
  } | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [toast, setToast] = useState<{ kind: "ok" | "error"; text: string } | null>(null);
  const [busyAction, setBusyAction] = useState<string | null>(null);
  const [confirmDelete, setConfirmDelete] = useState(false);

  const loadAll = useCallback(async (preferredId?: number | null) => {
    setLoading(true);
    setLoadError(null);
    try {
      const [sRes, cRes] = await Promise.all([
        api.sequences(),
        api.creators({ email_status: "safe", sort_by: "score", sort_dir: "desc", limit: 25 }),
      ]);
      setSequences(sRes.sequences);
      setSampleCreators(cRes.creators);
      setPreviewCreatorId((prev) => {
        if (prev !== undefined && cRes.creators.some((c) => c.id === prev)) return prev;
        return cRes.creators.length > 0 ? cRes.creators[0].id : undefined;
      });

      if (sRes.sequences.length > 0) {
        const wantId = preferredId !== undefined ? preferredId : activeId;
        const target = sRes.sequences.find((x) => x.id === wantId) || sRes.sequences[0];
        setActiveId(target.id);
        setDraft(JSON.parse(JSON.stringify(target)));
      } else {
        setActiveId(null);
        setDraft(null);
        setPreview(null);
      }
    } catch (e) {
      setLoadError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  }, [activeId]);

  useEffect(() => {
    loadAll();
  }, [refreshTick]);

  useEffect(() => {
    if (!activeId) return;
    api
      .previewSequence(activeId, previewCreatorId, previewStep)
      .then(setPreview)
      .catch(() => setPreview(null));
  }, [activeId, previewCreatorId, previewStep, sequences]);

  const selectSeq = (s: Sequence) => {
    setActiveId(s.id);
    setDraft(JSON.parse(JSON.stringify(s)));
    setPreviewStep(s.steps[0]?.step ?? 1);
    setConfirmDelete(false);
    setToast(null);
  };

  const updateStep = (idx: number, patch: Partial<SequenceStep>) => {
    if (!draft) return;
    const nextSteps = draft.steps.map((st, i) => (i === idx ? { ...st, ...patch } : st));
    setDraft({ ...draft, steps: nextSteps });
  };

  const insertVariable = (idx: number, variable: string) => {
    if (!draft) return;
    const step = draft.steps[idx];
    updateStep(idx, { body: `${step.body} ${variable}` });
  };

  const saveDraft = async () => {
    if (!draft) return;
    setBusyAction("save");
    setToast(null);
    try {
      const res = await api.updateSequence(draft.id, {
        name: draft.name,
        description: draft.description,
        product_name: draft.product_name,
        steps: draft.steps,
        send_window_start: draft.send_window_start,
        send_window_end: draft.send_window_end,
        daily_cap: draft.daily_cap,
        auto_stop_on_reply: draft.auto_stop_on_reply,
      });
      setToast({ kind: "ok", text: "Sequence saved! Live preview refreshed." });
      await loadAll(res.sequence.id);
      selectSeq(res.sequence);
      onDataChanged();
    } catch (e) {
      setToast({ kind: "error", text: `Save error: ${e instanceof Error ? e.message : String(e)}` });
    } finally {
      setBusyAction(null);
    }
  };

  const createNewSequence = async () => {
    setBusyAction("create");
    setToast(null);
    try {
      const res = await api.createSequence({
        name: `New Gifting Sequence #${sequences.length + 1}`,
        description: "3-step creator seeding template",
        product_name: "Solmere 18k Waterproof Rope Chain & Pearl Hoop Set",
        send_window_start: "09:00",
        send_window_end: "17:00",
        daily_cap: 35,
        auto_stop_on_reply: true,
        steps: [
          {
            step: 1,
            delay_days: 0,
            subject: 'Loved "{recent_video}" — quick gifting note for {first_name}',
            body: 'Hi {first_name},\n\nLoved "{recent_video}" on {handle}! Would love to gift you our {product} — zero posting obligation.\n\nCan I send a set your way?',
          },
          {
            step: 2,
            delay_days: 3,
            subject: "Re: Quick gifting note for {first_name}",
            body: "Hey {first_name}, quick follow-up to see if you'd like us to ship a {product} set this week!",
          },
          {
            step: 3,
            delay_days: 7,
            subject: "Closing the loop — {product}",
            body: "Hi {first_name}, last note from me! Reply anytime if you'd like to try the {product} later this season.",
          },
        ],
      });
      await loadAll(res.sequence.id);
      selectSeq(res.sequence);
      setToast({ kind: "ok", text: "Created new 3-step outreach sequence." });
      onDataChanged();
    } catch (e) {
      setToast({ kind: "error", text: `Create error: ${e instanceof Error ? e.message : String(e)}` });
    } finally {
      setBusyAction(null);
    }
  };

  const enrollTopFive = async () => {
    if (!draft) return;
    setBusyAction("enroll");
    setToast(null);
    try {
      const eligible = await api.creators({
        stage: "found",
        email_status: "safe",
        sort_by: "score",
        sort_dir: "desc",
        limit: 5,
      });
      const ids = eligible.creators.map((c) => c.id);
      if (ids.length === 0) {
        setToast({ kind: "error", text: "No uncontacted creators with verified safe emails found." });
        return;
      }
      const res = await api.enrollSequence(draft.id, ids);
      setToast({
        kind: "ok",
        text: `Enrolled ${res.enrolled_count} top-scoring verified creator(s) into "${draft.name}" (${res.skipped.length} skipped).`,
      });
      await loadAll(draft.id);
      onDataChanged();
    } catch (e) {
      setToast({ kind: "error", text: `Enroll error: ${e instanceof Error ? e.message : String(e)}` });
    } finally {
      setBusyAction(null);
    }
  };

  const handleDeleteSequence = async () => {
    if (!draft) return;
    setBusyAction("delete");
    setToast(null);
    try {
      await api.deleteSequence(draft.id);
      setConfirmDelete(false);
      await loadAll(null);
      setToast({ kind: "ok", text: "Sequence deleted." });
      onDataChanged();
    } catch (e) {
      setToast({ kind: "error", text: `Delete error: ${e instanceof Error ? e.message : String(e)}` });
    } finally {
      setBusyAction(null);
    }
  };

  if (loading && sequences.length === 0) {
    return (
      <div className="rounded-xl p-10 bg-white dark:bg-[#111114] border border-zinc-200 dark:border-zinc-800/80 text-center text-sm text-zinc-500">
        Loading outreach sequences...
      </div>
    );
  }

  if (loadError && sequences.length === 0) {
    return (
      <div className="rounded-xl p-6 bg-red-500/10 border border-red-500/30 text-sm text-red-700 dark:text-red-300 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <AlertCircle className="w-4 h-4 shrink-0" />
          <span>Failed to load sequences: {loadError}</span>
        </div>
        <button
          onClick={() => loadAll()}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-red-600 hover:bg-red-500 text-white"
        >
          <RefreshCw className="w-3.5 h-3.5" /> Retry
        </button>
      </div>
    );
  }

  if (sequences.length === 0) {
    return (
      <div className="rounded-xl p-10 bg-white dark:bg-[#111114] border border-zinc-200 dark:border-zinc-800/80 text-center space-y-3">
        <div className="text-sm font-semibold text-zinc-900 dark:text-zinc-100">No outreach sequences yet</div>
        <p className="text-xs text-zinc-500 max-w-md mx-auto">
          Create a 3-step creator gifting sequence with merge variables, send windows, daily caps, and automatic CAN-SPAM
          footers.
        </p>
        <button
          disabled={busyAction !== null}
          onClick={createNewSequence}
          className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-xs font-semibold bg-emerald-600 hover:bg-emerald-500 text-white disabled:opacity-50"
        >
          <Plus className="w-3.5 h-3.5" /> Create First Sequence
        </button>
      </div>
    );
  }

  return (
    <div className="grid lg:grid-cols-12 gap-4 items-start">
      {/* Left Rail: Sequence List */}
      <div className="lg:col-span-3 rounded-xl bg-white dark:bg-[#111114] border border-zinc-200 dark:border-zinc-800/80 overflow-hidden">
        <div className="p-3.5 border-b border-zinc-200 dark:border-zinc-800/80 flex items-center justify-between">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-zinc-500">Sequences</h2>
          <button
            disabled={busyAction !== null}
            onClick={createNewSequence}
            className="inline-flex items-center gap-1 px-2 py-1 rounded-md text-[11px] font-medium bg-emerald-600 hover:bg-emerald-500 text-white disabled:opacity-50"
          >
            <Plus className="w-3 h-3" /> New
          </button>
        </div>
        <div className="divide-y divide-zinc-200/70 dark:divide-zinc-800/60">
          {sequences.map((s) => (
            <button
              key={s.id}
              onClick={() => selectSeq(s)}
              className={`w-full text-left p-3.5 transition-colors ${
                activeId === s.id
                  ? "bg-emerald-500/10 border-l-2 border-emerald-500"
                  : "hover:bg-zinc-50 dark:hover:bg-zinc-900/50"
              }`}
            >
              <div className="text-xs font-semibold text-zinc-900 dark:text-zinc-100">{s.name}</div>
              <div className="text-[11px] text-zinc-500 mt-1 flex items-center justify-between font-mono">
                <span>
                  {s.steps.length} steps · cap {s.daily_cap}/d
                </span>
                <span>{s.enrolled_count ?? 0} enrolled</span>
              </div>
            </button>
          ))}
        </div>
      </div>

      {/* Middle: 3-Step Sequence Editor */}
      {draft && (
        <div className="lg:col-span-5 space-y-4">
          <div className="rounded-xl p-4 bg-white dark:bg-[#111114] border border-zinc-200 dark:border-zinc-800/80 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <input
                type="text"
                aria-label="Sequence name"
                value={draft.name}
                onChange={(e) => setDraft({ ...draft, name: e.target.value })}
                className="text-sm font-semibold bg-transparent text-zinc-900 dark:text-zinc-100 focus:outline-none border-b border-transparent focus:border-emerald-500 flex-1 min-w-[160px]"
              />
              <div className="flex flex-wrap items-center gap-1.5">
                <button
                  disabled={busyAction !== null}
                  onClick={enrollTopFive}
                  className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs font-medium bg-zinc-100 dark:bg-zinc-900 hover:bg-zinc-200 dark:hover:bg-zinc-800 border border-zinc-300 dark:border-zinc-700 text-zinc-800 dark:text-zinc-200 disabled:opacity-50"
                >
                  <MailPlus className="w-3.5 h-3.5 text-emerald-500" />
                  {busyAction === "enroll" ? "Enrolling..." : "Enroll Top 5"}
                </button>
                <button
                  disabled={busyAction !== null}
                  onClick={saveDraft}
                  className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg text-xs font-semibold bg-emerald-600 hover:bg-emerald-500 text-white disabled:opacity-50"
                >
                  <Save className="w-3.5 h-3.5" /> {busyAction === "save" ? "Saving..." : "Save"}
                </button>
                {sequences.length > 1 &&
                  (!confirmDelete ? (
                    <button
                      disabled={busyAction !== null}
                      onClick={() => setConfirmDelete(true)}
                      className="p-1.5 rounded-lg text-zinc-500 hover:text-red-500 hover:bg-red-500/10"
                      title="Delete sequence"
                      aria-label="Delete sequence"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  ) : (
                    <div className="inline-flex items-center gap-1">
                      <button
                        onClick={() => setConfirmDelete(false)}
                        className="px-2 py-1 rounded text-[11px] text-zinc-500 hover:bg-zinc-200 dark:hover:bg-zinc-800"
                      >
                        Cancel
                      </button>
                      <button
                        disabled={busyAction !== null}
                        onClick={handleDeleteSequence}
                        className="px-2 py-1 rounded text-[11px] font-semibold bg-red-600 hover:bg-red-500 text-white"
                      >
                        Confirm
                      </button>
                    </div>
                  ))}
              </div>
            </div>

            {toast && (
              <div
                className={`text-xs px-3 py-2 rounded-lg border ${
                  toast.kind === "error"
                    ? "bg-red-500/10 border-red-500/30 text-red-700 dark:text-red-300"
                    : "bg-emerald-500/10 border-emerald-500/25 text-emerald-700 dark:text-emerald-300"
                }`}
              >
                {toast.text}
              </div>
            )}

            <div className="grid sm:grid-cols-2 gap-2.5 text-xs">
              <div>
                <label className="text-[11px] text-zinc-500 block mb-1">
                  Product (<code className="font-mono">{"{product}"}</code>)
                </label>
                <input
                  type="text"
                  value={draft.product_name}
                  onChange={(e) => setDraft({ ...draft, product_name: e.target.value })}
                  className="w-full rounded-lg px-2.5 py-1.5 bg-zinc-50 dark:bg-[#0b0b0e] border border-zinc-300 dark:border-zinc-800 text-zinc-900 dark:text-zinc-100"
                />
              </div>
              <div className="grid grid-cols-3 gap-1.5">
                <div>
                  <label className="text-[11px] text-zinc-500 block mb-1">Start</label>
                  <input
                    type="text"
                    value={draft.send_window_start}
                    onChange={(e) => setDraft({ ...draft, send_window_start: e.target.value })}
                    placeholder="09:00"
                    className="w-full rounded-lg px-2 py-1.5 bg-zinc-50 dark:bg-[#0b0b0e] border border-zinc-300 dark:border-zinc-800 text-zinc-900 dark:text-zinc-100 font-mono"
                  />
                </div>
                <div>
                  <label className="text-[11px] text-zinc-500 block mb-1">End</label>
                  <input
                    type="text"
                    value={draft.send_window_end}
                    onChange={(e) => setDraft({ ...draft, send_window_end: e.target.value })}
                    placeholder="17:00"
                    className="w-full rounded-lg px-2 py-1.5 bg-zinc-50 dark:bg-[#0b0b0e] border border-zinc-300 dark:border-zinc-800 text-zinc-900 dark:text-zinc-100 font-mono"
                  />
                </div>
                <div>
                  <label className="text-[11px] text-zinc-500 block mb-1">Cap/day</label>
                  <input
                    type="number"
                    min={1}
                    max={500}
                    value={draft.daily_cap}
                    onChange={(e) => setDraft({ ...draft, daily_cap: Number(e.target.value) })}
                    className="w-full rounded-lg px-2 py-1.5 bg-zinc-50 dark:bg-[#0b0b0e] border border-zinc-300 dark:border-zinc-800 text-zinc-900 dark:text-zinc-100 font-mono"
                  />
                </div>
              </div>
            </div>

            <label className="inline-flex items-center gap-2 text-xs text-zinc-600 dark:text-zinc-300">
              <input
                type="checkbox"
                checked={draft.auto_stop_on_reply}
                onChange={(e) => setDraft({ ...draft, auto_stop_on_reply: e.target.checked })}
                className="accent-emerald-500"
              />
              Auto-stop remaining follow-ups immediately when creator replies or unsubscribes
            </label>
          </div>

          {draft.steps.map((st, idx) => (
            <div
              key={st.step}
              className="rounded-xl p-4 bg-white dark:bg-[#111114] border border-zinc-200 dark:border-zinc-800/80 space-y-2.5"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span className="px-2 py-0.5 rounded-md text-[11px] font-mono font-semibold bg-emerald-500/15 text-emerald-700 dark:text-emerald-300">
                    Step {st.step}
                  </span>
                  <span className="text-[11px] text-zinc-500">
                    {st.delay_days === 0 ? "Send immediately (in window)" : `Wait +${st.delay_days} days`}
                  </span>
                </div>
                <div className="flex items-center gap-2 text-xs">
                  <label className="text-[11px] text-zinc-500">Delay days:</label>
                  <input
                    type="number"
                    min={0}
                    max={60}
                    value={st.delay_days}
                    onChange={(e) => updateStep(idx, { delay_days: Number(e.target.value) })}
                    className="w-14 rounded px-2 py-1 bg-zinc-50 dark:bg-[#0b0b0e] border border-zinc-300 dark:border-zinc-800 text-zinc-900 dark:text-zinc-100 font-mono text-xs"
                  />
                </div>
              </div>

              <input
                type="text"
                value={st.subject}
                onChange={(e) => updateStep(idx, { subject: e.target.value })}
                placeholder="Subject line"
                className="w-full text-xs font-medium rounded-lg px-3 py-2 bg-zinc-50 dark:bg-[#0b0b0e] border border-zinc-300 dark:border-zinc-800 text-zinc-900 dark:text-zinc-100 focus:outline-none focus:border-emerald-500"
              />

              <textarea
                rows={5}
                value={st.body}
                onChange={(e) => updateStep(idx, { body: e.target.value })}
                className="w-full text-xs leading-relaxed rounded-lg px-3 py-2 bg-zinc-50 dark:bg-[#0b0b0e] border border-zinc-300 dark:border-zinc-800 text-zinc-900 dark:text-zinc-100 focus:outline-none focus:border-emerald-500 font-sans"
              />

              <div className="flex flex-wrap items-center gap-1.5">
                <span className="text-[10px] uppercase tracking-wider text-zinc-500 mr-1">Insert:</span>
                {VARIABLES.map((v) => (
                  <button
                    key={v}
                    type="button"
                    onClick={() => insertVariable(idx, v)}
                    className="px-2 py-0.5 rounded bg-zinc-100 dark:bg-zinc-900 hover:bg-emerald-500/15 hover:text-emerald-600 dark:hover:text-emerald-400 border border-zinc-300 dark:border-zinc-800 text-[11px] font-mono text-zinc-600 dark:text-zinc-300"
                  >
                    {v}
                  </button>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Right: Live Rendered Preview with CAN-SPAM Footer */}
      <div className="lg:col-span-4 rounded-xl bg-white dark:bg-[#111114] border border-zinc-200 dark:border-zinc-800/80 overflow-hidden lg:sticky lg:top-20">
        <div className="p-4 border-b border-zinc-200 dark:border-zinc-800/80 space-y-2.5">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Eye className="w-4 h-4 text-emerald-500" />
              <h2 className="text-xs font-semibold uppercase tracking-wider text-zinc-500">Live Preview</h2>
            </div>
            <div className="flex items-center gap-1">
              {(draft?.steps ?? []).map((st) => (
                <button
                  key={st.step}
                  onClick={() => setPreviewStep(st.step)}
                  className={`px-2 py-0.5 rounded text-[11px] font-mono ${
                    previewStep === st.step
                      ? "bg-emerald-600 text-white"
                      : "bg-zinc-100 dark:bg-zinc-900 text-zinc-600 dark:text-zinc-400"
                  }`}
                >
                  S{st.step}
                </button>
              ))}
            </div>
          </div>

          {sampleCreators.length > 0 ? (
            <select
              aria-label="Preview creator"
              value={previewCreatorId ?? ""}
              onChange={(e) => setPreviewCreatorId(Number(e.target.value))}
              className="w-full text-xs rounded-lg px-2.5 py-1.5 bg-zinc-50 dark:bg-[#0b0b0e] border border-zinc-300 dark:border-zinc-800 text-zinc-900 dark:text-zinc-100"
            >
              {sampleCreators.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.display_name} (@{c.handle}) · {c.platform}
                </option>
              ))}
            </select>
          ) : (
            <div className="text-[11px] text-zinc-500">Previewing with sample placeholder creator</div>
          )}
        </div>

        {preview ? (
          <div className="p-4 space-y-3 text-xs">
            <div className="space-y-1 pb-3 border-b border-zinc-200 dark:border-zinc-800/80">
              <div className="flex gap-2">
                <span className="text-zinc-500 w-12 shrink-0">From:</span>
                <span className="font-mono text-[11px] text-zinc-700 dark:text-zinc-300 truncate">
                  {preview.from_email}
                </span>
              </div>
              <div className="flex gap-2">
                <span className="text-zinc-500 w-12 shrink-0">To:</span>
                <span className="font-mono text-[11px] text-zinc-700 dark:text-zinc-300 truncate">
                  {preview.to_email}
                </span>
              </div>
              <div className="flex gap-2">
                <span className="text-zinc-500 w-12 shrink-0">Subj:</span>
                <span className="font-semibold text-zinc-900 dark:text-zinc-100">{preview.subject}</span>
              </div>
            </div>

            <pre className="whitespace-pre-wrap break-words font-sans text-xs leading-relaxed text-zinc-700 dark:text-zinc-300 bg-zinc-50 dark:bg-[#0b0b0e] p-3.5 rounded-lg border border-zinc-200 dark:border-zinc-800/80">
              {preview.body_text}
            </pre>

            <div className="flex items-center gap-1.5 text-[11px] text-emerald-600 dark:text-emerald-400">
              <ShieldCheck className="w-3.5 h-3.5 shrink-0" />
              <span>CAN-SPAM footer + one-click unsubscribe automatically appended to every step.</span>
            </div>
          </div>
        ) : (
          <div className="p-6 text-xs text-zinc-500">Save changes to render live preview.</div>
        )}
      </div>
    </div>
  );
};
