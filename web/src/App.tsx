import React, { useEffect, useState } from "react";
import {
  AlertCircle,
  BarChart3,
  ExternalLink,
  Inbox,
  Kanban,
  Layers,
  Moon,
  Send,
  Settings,
  Sun,
  Users,
} from "lucide-react";
import { api } from "./api";
import type { HealthResponse } from "./types";
import { CreatorDrawer } from "./components/CreatorDrawer";
import { OverviewView } from "./views/OverviewView";
import { CreatorsView } from "./views/CreatorsView";
import { PipelineView } from "./views/PipelineView";
import { SequencesView } from "./views/SequencesView";
import { OutboxView } from "./views/OutboxView";
import { SettingsView } from "./views/SettingsView";

type TabId = "overview" | "creators" | "pipeline" | "sequences" | "outbox" | "settings";

const NAV_ITEMS: { id: TabId; label: string; icon: React.ComponentType<{ className?: string }> }[] = [
  { id: "overview", label: "Overview", icon: BarChart3 },
  { id: "creators", label: "Discover & Search", icon: Users },
  { id: "pipeline", label: "Pipeline & Seeding", icon: Kanban },
  { id: "sequences", label: "Sequences", icon: Send },
  { id: "outbox", label: "Outbox", icon: Inbox },
  { id: "settings", label: "Settings & Connect", icon: Settings },
];

export default function App() {
  const [activeTab, setActiveTab] = useState<TabId>("overview");
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthError, setHealthError] = useState(false);
  const [selectedCreatorId, setSelectedCreatorId] = useState<number | null>(null);
  const [refreshTick, setRefreshTick] = useState(0);
  const [dark, setDark] = useState<boolean>(() => {
    try {
      const saved = localStorage.getItem("occ_theme") || localStorage.getItem("fcc_theme");
      return saved ? saved === "dark" : true;
    } catch {
      return true;
    }
  });

  useEffect(() => {
    const root = document.documentElement;
    if (dark) {
      root.classList.add("dark");
      try {
        localStorage.setItem("occ_theme", "dark");
      } catch {
        // ignore storage restrictions
      }
    } else {
      root.classList.remove("dark");
      try {
        localStorage.setItem("occ_theme", "light");
      } catch {
        // ignore storage restrictions
      }
    }
  }, [dark]);

  const loadHealth = () => {
    api
      .health()
      .then((h) => {
        setHealth(h);
        setHealthError(false);
      })
      .catch(() => {
        setHealth(null);
        setHealthError(true);
      });
  };

  useEffect(() => {
    loadHealth();
  }, [refreshTick]);

  const bumpRefresh = () => setRefreshTick((t) => t + 1);

  return (
    <div className="min-h-screen flex bg-zinc-50 dark:bg-transparent text-zinc-900 dark:text-zinc-100 transition-colors">
      {/* Sidebar */}
      <aside className="w-60 shrink-0 hidden md:flex flex-col bg-white dark:bg-[#090b12]/90 dark:backdrop-blur-xl border-r border-zinc-200 dark:border-white/[0.06] sticky top-0 h-screen">
        {/* AI Commerce Wordmark + Product Name */}
        <div className="px-5 py-4 border-b border-zinc-200 dark:border-white/[0.06]">
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 rounded-xl bg-gradient-to-br from-violet-500 to-indigo-600 shadow-lg shadow-violet-500/25 ring-1 ring-white/15 flex items-center justify-center text-white shrink-0">
              <Layers className="w-4 h-4" />
            </div>
            <div className="min-w-0">
              <div className="text-[10px] font-bold uppercase tracking-[0.18em] text-violet-600 dark:text-violet-400">
                AI COMMERCE
              </div>
              <div className="text-sm font-semibold tracking-tight text-zinc-900 dark:text-zinc-50 leading-tight truncate">
                Open Creator CRM
              </div>
            </div>
          </div>
          <div className="mt-2.5">
            <span className="inline-flex items-center px-2 py-0.5 rounded-md text-[10px] font-semibold uppercase tracking-[0.1em] bg-violet-500/15 text-violet-700 dark:text-violet-300 ring-1 ring-violet-500/25">
              $0/MO OPEN SOURCE
            </span>
          </div>
        </div>

        {/* Navigation */}
        <nav className="flex-1 p-3 space-y-1">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = activeTab === item.id;
            return (
              <button
                key={item.id}
                onClick={() => setActiveTab(item.id)}
                className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-lg text-xs font-medium transition-all ${
                  active
                    ? "bg-gradient-to-r from-violet-500/20 to-indigo-500/10 text-violet-700 dark:text-violet-300 ring-1 ring-violet-500/30 shadow-sm"
                    : "text-zinc-600 dark:text-zinc-400 hover:text-zinc-900 dark:hover:text-zinc-100 hover:bg-zinc-100 dark:hover:bg-white/[0.04]"
                }`}
              >
                <Icon className="w-4 h-4 shrink-0" />
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>

        {/* Sidebar Footer */}
        <div className="p-3 border-t border-zinc-200 dark:border-white/[0.06] space-y-2">
          <button
            onClick={() => setDark((d) => !d)}
            className="w-full flex items-center justify-between px-3 py-2 rounded-lg text-xs text-zinc-600 dark:text-zinc-400 hover:bg-zinc-100 dark:hover:bg-white/[0.05] transition-colors"
            aria-label="Toggle color theme"
          >
            <span>{dark ? "Obsidian Dark" : "Clean Light"}</span>
            {dark ? <Moon className="w-3.5 h-3.5 text-violet-400" /> : <Sun className="w-3.5 h-3.5 text-amber-500" />}
          </button>

          <a
            href="https://ai-commerce-community.up.railway.app"
            target="_blank"
            rel="noreferrer"
            className="flex items-center justify-between px-3 py-2 rounded-lg text-xs font-medium bg-zinc-100 dark:bg-white/[0.04] hover:bg-violet-500/10 border border-zinc-200 dark:border-white/[0.08] text-zinc-700 dark:text-zinc-300 hover:text-violet-600 dark:hover:text-violet-300 transition-colors"
          >
            <span>AI Commerce Community</span>
            <ExternalLink className="w-3.5 h-3.5" />
          </a>
        </div>
      </aside>

      {/* Main Column */}
      <div className="flex-1 min-w-0 flex flex-col">
        {/* Top Bar */}
        <header className="sticky top-0 z-30 h-14 px-3 sm:px-6 flex items-center justify-between gap-2 bg-white/90 dark:bg-[#06070c]/80 backdrop-blur-xl border-b border-zinc-200 dark:border-white/[0.06]">
          <div className="flex items-center gap-2 min-w-0">
            {/* Mobile Brand + Nav Select */}
            <div className="md:hidden w-7 h-7 rounded-lg bg-gradient-to-br from-violet-500 to-indigo-600 shadow-lg shadow-violet-500/25 ring-1 ring-white/15 flex items-center justify-center text-white shrink-0">
              <Layers className="w-4 h-4" />
            </div>
            <select
              aria-label="Navigate section"
              value={activeTab}
              onChange={(e) => setActiveTab(e.target.value as TabId)}
              className="md:hidden text-xs font-medium rounded-lg px-2 py-1.5 bg-zinc-100 dark:bg-zinc-900 border border-zinc-300 dark:border-zinc-800 text-zinc-900 dark:text-zinc-100 max-w-[165px]"
            >
              {NAV_ITEMS.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.label}
                </option>
              ))}
            </select>
            <div className="hidden md:flex items-center gap-2 text-xs text-zinc-500">
              <span className="font-medium text-zinc-900 dark:text-zinc-100">
                {NAV_ITEMS.find((i) => i.id === activeTab)?.label}
              </span>
              <span>·</span>
              <span>Discovery, Contacts & Seeding Outreach</span>
            </div>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            {healthError ? (
              <button
                onClick={loadHealth}
                className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-semibold tracking-wide bg-red-500/15 text-red-700 dark:text-red-300 border border-red-500/35"
                title="Unable to reach backend API — click to retry"
              >
                <AlertCircle className="w-3 h-3" />
                API OFFLINE
              </button>
            ) : health?.mode === "demo" ? (
              <button
                onClick={() => setActiveTab("settings")}
                className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-semibold tracking-wide bg-amber-500/15 text-amber-700 dark:text-amber-300 border border-amber-500/35 hover:bg-amber-500/25 transition-colors"
                title="Running on deterministic demo dataset — click to connect live API keys"
              >
                <span className="w-1.5 h-1.5 rounded-full bg-amber-400 animate-pulse" />
                DEMO DATA
              </button>
            ) : health?.mode === "live" ? (
              <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-semibold tracking-wide bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border border-emerald-500/35">
                <span className="w-1.5 h-1.5 rounded-full bg-emerald-400" />
                LIVE MODE
              </span>
            ) : null}

            <button
              onClick={() => setDark((d) => !d)}
              className="md:hidden p-1.5 rounded-lg border border-zinc-200 dark:border-zinc-800 text-zinc-600 dark:text-zinc-400 hover:bg-zinc-100 dark:hover:bg-zinc-900"
              aria-label="Toggle theme"
              title={dark ? "Switch to light mode" : "Switch to dark mode"}
            >
              {dark ? <Moon className="w-4 h-4 text-emerald-400" /> : <Sun className="w-4 h-4 text-amber-500" />}
            </button>
          </div>
        </header>

        {/* Page Body */}
        <main className="flex-1 p-3 sm:p-6 max-w-[1600px] w-full mx-auto">
          {activeTab === "overview" && (
            <OverviewView
              onSelectCreator={setSelectedCreatorId}
              onNavigate={(tab) => setActiveTab(tab as TabId)}
              refreshTick={refreshTick}
              dark={dark}
              mode={health?.mode ?? "demo"}
            />
          )}
          {activeTab === "creators" && (
            <CreatorsView
              onSelectCreator={setSelectedCreatorId}
              onDataChanged={bumpRefresh}
              refreshTick={refreshTick}
            />
          )}
          {activeTab === "pipeline" && (
            <PipelineView
              onSelectCreator={setSelectedCreatorId}
              onDataChanged={bumpRefresh}
              refreshTick={refreshTick}
            />
          )}
          {activeTab === "sequences" && (
            <SequencesView onDataChanged={bumpRefresh} refreshTick={refreshTick} />
          )}
          {activeTab === "outbox" && (
            <OutboxView
              onSelectCreator={setSelectedCreatorId}
              onDataChanged={bumpRefresh}
              refreshTick={refreshTick}
            />
          )}
          {activeTab === "settings" && (
            <SettingsView onSettingsUpdated={bumpRefresh} refreshTick={refreshTick} />
          )}
        </main>
      </div>

      {/* Creator Profile Slide-over Drawer */}
      <CreatorDrawer
        creatorId={selectedCreatorId}
        onClose={() => setSelectedCreatorId(null)}
        onChanged={bumpRefresh}
      />
    </div>
  );
}
