import {
  Activity,
  BarChart3,
  Camera,
  Compass,
  Cpu,
  Crosshair,
  Crown,
  Database,
  Flame,
  GitBranch,
  Grid3X3,
  Hammer,
  History,
  Map,
  Menu,
  Radio,
  RefreshCw,
  ScanSearch,
  Settings,
  Shield,
  ShieldAlert,
  Swords,
  Target,
  Users,
  X,
} from 'lucide-react';
import { useState, type ReactNode } from 'react';
import { useWarRoom } from '../../app/WarRoomContext';
import { GameButton } from '../game/GameButton';
import type { ScreenId } from '../../types/warRoom';
import { ErrorBanner } from '../ui/ErrorBanner';
import { StatusBadge } from '../ui/StatusBadge';

interface NavItem {
  id: ScreenId;
  label: string;
  shortDesc: string;
  icon: ReactNode;
}

const CITADEL_NAV_ITEMS: NavItem[] = [
  {
    id: 'command-center',
    label: 'War Command Center',
    shortDesc: 'Citadel Lobby & Intel',
    icon: <Shield className="h-4 w-4" />,
  },
  {
    id: 'agent-council',
    label: 'AI Agent Council',
    shortDesc: '9 War Commanders',
    icon: <Crown className="h-4 w-4" />,
  },
  {
    id: 'history-reports',
    label: 'History / Reports',
    shortDesc: 'War Chronicles',
    icon: <History className="h-4 w-4" />,
  },
  {
    id: 'settings',
    label: 'Settings',
    shortDesc: 'Diagnostics & Providers',
    icon: <Settings className="h-4 w-4" />,
  },
];

const MODULE_1_NAV_ITEMS: NavItem[] = [
  {
    id: 'players',
    label: 'Player Management',
    shortDesc: 'Roster & Attacks',
    icon: <Users className="h-4 w-4" />,
  },
  {
    id: 'targets',
    label: 'Enemy Targets',
    shortDesc: 'Bases & Capacity',
    icon: <Target className="h-4 w-4" />,
  },
  {
    id: 'assessments',
    label: 'Compatibility Matrix',
    shortDesc: 'Verified Scores',
    icon: <Grid3X3 className="h-4 w-4" />,
  },
  {
    id: 'optimizer',
    label: 'War Optimizer',
    shortDesc: 'OR-Tools CP-SAT',
    icon: <Cpu className="h-4 w-4" />,
  },
  {
    id: 'results',
    label: 'Explainable Results',
    shortDesc: 'Assignments & Proof',
    icon: <Crosshair className="h-4 w-4" />,
  },
  {
    id: 'evaluation',
    label: 'Evaluation Dashboard',
    shortDesc: 'Baseline & History',
    icon: <BarChart3 className="h-4 w-4" />,
  },
  {
    id: 'war-predictor',
    label: 'War Attack Predictor',
    shortDesc: 'Pre-Attack ML & CoC API',
    icon: <Activity className="h-4 w-4" />,
  },
];

const MODULE_2_NAV_ITEMS: NavItem[] = [
  {
    id: 'visual-war-room',
    label: 'Visual War Room',
    shortDesc: 'Screenshot / Video / Live',
    icon: <Camera className="h-4 w-4" />,
  },
  {
    id: 'scout-intelligence',
    label: 'Scout Intelligence',
    shortDesc: 'Detect & Confirm Bases',
    icon: <ScanSearch className="h-4 w-4" />,
  },
  {
    id: 'threat-map',
    label: 'Threat Map',
    shortDesc: 'Defense & CC Coverage',
    icon: <Flame className="h-4 w-4" />,
  },
  {
    id: 'army-config',
    label: 'Army Configuration',
    shortDesc: 'Troops, Heroes, Spells',
    icon: <Swords className="h-4 w-4" />,
  },
  {
    id: 'battle-tactician',
    label: 'Battle Tactician',
    shortDesc: 'Strategies & Funneling',
    icon: <Compass className="h-4 w-4" />,
  },
  {
    id: 'red-team-critic',
    label: 'Red Team & Critic',
    shortDesc: 'Traps, Risks & Validator',
    icon: <ShieldAlert className="h-4 w-4" />,
  },
  {
    id: 'counterfactual-lab',
    label: 'Counterfactual Lab',
    shortDesc: 'What-If Stress Tests',
    icon: <GitBranch className="h-4 w-4" />,
  },
  {
    id: 'attack-blueprint',
    label: 'Attack Blueprint',
    shortDesc: 'Interactive Base Overlay',
    icon: <Map className="h-4 w-4" />,
  },
  {
    id: 'live-assistant',
    label: 'Live Raid Assistant',
    shortDesc: 'Screen Share Callouts',
    icon: <Radio className="h-4 w-4" />,
  },
];

const MODULE_3_NAV_ITEMS: NavItem[] = [
  {
    id: 'village-progression',
    label: 'Village Progression',
    shortDesc: 'Builders, Lab & Chief',
    icon: <Hammer className="h-4 w-4" />,
  },
];

const ALL_NAV_ITEMS = [
  ...CITADEL_NAV_ITEMS,
  ...MODULE_1_NAV_ITEMS,
  ...MODULE_2_NAV_ITEMS,
  ...MODULE_3_NAV_ITEMS,
];

export function CommandShell({ children }: { children: ReactNode }) {
  const {
    activeScreen,
    setActiveScreen,
    health,
    wars,
    activeWarId,
    activeWar,
    setActiveWarId,
    intelligenceReport,
    moduleStatuses,
    isLoading,
    errorMessage,
    clearError,
    refreshAll,
  } = useWarRoom();

  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  function renderNavGroup(title: string, items: NavItem[], accent: 'gold' | 'emerald' | 'amber') {
    const labelColor =
      accent === 'gold'
        ? 'text-amber-300'
        : accent === 'emerald'
          ? 'text-emerald-300'
          : 'text-orange-300';
    return (
      <div className="space-y-1">
        <div className={`px-2 pt-3 pb-1 font-mono text-[10px] font-bold tracking-widest uppercase ${labelColor}`}>
          {title}
        </div>
        {items.map((item) => {
          const active = activeScreen === item.id;
          return (
            <button
              key={item.id}
              type="button"
              aria-current={active ? 'page' : undefined}
              onClick={() => {
                setActiveScreen(item.id);
                setMobileMenuOpen(false);
              }}
              className={`flex w-full items-center gap-3 rounded-xl border-2 px-3 py-2 text-left transition-all duration-150 ${
                active
                  ? 'border-amber-400/75 bg-gradient-to-r from-[#2c4b34] to-[#1a3322] text-amber-50 shadow-[0_3px_0_#4c3310]'
                  : 'border-transparent text-emerald-100/70 hover:border-amber-600/35 hover:bg-black/30 hover:text-amber-50'
              }`}
            >
              <span className={active ? 'text-amber-300' : 'text-emerald-400/70'}>{item.icon}</span>
              <div className="min-w-0 flex-1">
                <div className="truncate text-xs font-semibold">{item.label}</div>
                <div className="truncate font-mono text-[10px] opacity-65">{item.shortDesc}</div>
              </div>
            </button>
          );
        })}
      </div>
    );
  }

  const sidebarContent = (
    <div className="flex h-full flex-col justify-between bg-gradient-to-b from-[#13251a] via-[#0d1a12] to-[#08100c]">
      <div className="overflow-y-auto">
        <div className="game-wood-bar border-b-2 px-4 py-4">
          <div className="flex items-center gap-3">
            <img
              src="/assets/clashmind-emblem.png"
              alt="ClashMind AI Crest"
              className="h-10 w-10 rounded-xl border-2 border-amber-400/70 bg-black/40 object-cover shadow"
            />
            <div>
              <div className="font-game-display text-sm font-extrabold tracking-wider text-amber-200 uppercase">
                ClashMind AI
              </div>
              <div className="font-mono text-[10px] tracking-widest text-emerald-300 uppercase">
                War Citadel Command
              </div>
            </div>
          </div>
        </div>

        <nav aria-label="War Command Navigation" className="space-y-1 p-3">
          {renderNavGroup('Citadel & Council', CITADEL_NAV_ITEMS, 'gold')}
          {renderNavGroup('Module 1 // War Intelligence', MODULE_1_NAV_ITEMS, 'gold')}
          {renderNavGroup('Module 2 // Visual Attack Lab', MODULE_2_NAV_ITEMS, 'emerald')}
          {renderNavGroup('Module 3 // Village Command', MODULE_3_NAV_ITEMS, 'amber')}
        </nav>
      </div>

      <div className="space-y-2.5 border-t-2 border-amber-700/35 bg-black/30 p-3">
        <div className="rounded-xl border border-amber-500/30 bg-[#101f16] p-3">
          <div className="mb-1.5 font-mono text-[10px] font-bold tracking-widest text-amber-300/90 uppercase">
            Module Readiness
          </div>
          <div className="space-y-1.5 text-xs">
            {(moduleStatuses.length > 0
              ? moduleStatuses
              : [
                  { module_id: 'module_1', name: 'War Intelligence', implemented: true, status_note: 'Active' },
                  { module_id: 'module_2', name: 'Visual Attack Lab', implemented: true, status_note: 'Active' },
                  { module_id: 'module_3', name: 'Village Progression', implemented: false, status_note: 'Contract' },
                ]
            ).map((mod) => (
              <div key={mod.module_id} className="flex items-center justify-between gap-2">
                <span className="truncate text-[11px] text-amber-50/85">{mod.name}</span>
                <StatusBadge tone={mod.implemented ? 'green' : 'slate'}>
                  {mod.implemented ? 'LIVE' : 'PLANNED'}
                </StatusBadge>
              </div>
            ))}
          </div>
        </div>

        <div className="rounded-xl border border-amber-500/30 bg-[#101f16] p-3 text-[11px] text-emerald-100/80">
          <div className="flex items-center justify-between">
            <span className="flex items-center gap-1.5 font-mono text-[10px] uppercase">
              <Database className="h-3.5 w-3.5 text-amber-300" />
              SQLite Link
            </span>
            <StatusBadge tone={health?.database_connected ? 'green' : 'red'}>
              {health?.database_connected ? 'CONNECTED' : 'OFFLINE'}
            </StatusBadge>
          </div>
          <div className="mt-1 font-mono text-[10px] text-slate-400">
            API {health?.version ?? '0.1.0'} · /api/v1
          </div>
        </div>
      </div>
    </div>
  );

  const currentScreenTitle = ALL_NAV_ITEMS.find((i) => i.id === activeScreen)?.label ?? 'War Command Center';
  const liveStatusText = isLoading
    ? `Loading ${currentScreenTitle} workspace data.`
    : `${currentScreenTitle}${activeWar ? ` for ${activeWar.name}` : ''}.`;

  return (
    <div className="min-h-screen text-amber-50 lg:flex">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-50 focus:rounded-lg focus:border-2 focus:border-amber-300 focus:bg-[#09130d] focus:px-4 focus:py-2 focus:text-xs focus:font-bold focus:text-amber-100"
      >
        Skip to main content
      </a>
      <div className="sr-only" aria-live="polite" aria-atomic="true">
        {liveStatusText}
      </div>
      {/* Desktop Citadel Sidebar */}
      <aside aria-label="Primary Sidebar Navigation" className="hidden w-72 shrink-0 border-r-2 border-[#6a4822] lg:block">
        {sidebarContent}
      </aside>

      {/* Mobile Drawer */}
      {mobileMenuOpen && (
        <div id="mobile-nav-drawer" className="fixed inset-0 z-50 flex lg:hidden">
          <div className="fixed inset-0 bg-black/75" aria-hidden="true" onClick={() => setMobileMenuOpen(false)} />
          <aside aria-label="Mobile Navigation" className="relative z-10 w-72 border-r-2 border-[#6a4822]">
            <button
              type="button"
              onClick={() => setMobileMenuOpen(false)}
              aria-label="Close navigation menu"
              className="absolute top-3 right-3 z-20 rounded-lg border border-amber-400/40 bg-black/50 p-1.5 text-amber-200"
            >
              <X className="h-4 w-4" />
            </button>
            {sidebarContent}
          </aside>
        </div>
      )}

      {/* Main Command Workspace */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="game-wood-bar sticky top-0 z-30 border-b-2">
          <div className="flex flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6">
            <div className="flex items-center gap-3">
              <button
                type="button"
                onClick={() => setMobileMenuOpen(true)}
                aria-label="Open navigation menu"
                aria-expanded={mobileMenuOpen}
                aria-controls="mobile-nav-drawer"
                className="rounded-lg border-2 border-amber-500/40 bg-black/35 p-2 text-amber-200 lg:hidden"
              >
                <Menu className="h-4 w-4" />
              </button>
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <Activity className="h-4 w-4 text-amber-300" />
                  <h1 className="font-game-display text-sm font-bold text-amber-100 sm:text-base">
                    {ALL_NAV_ITEMS.find((i) => i.id === activeScreen)?.label ?? 'War Command Center'}
                  </h1>
                  {activeWar?.is_synthetic_fixture && (
                    <StatusBadge tone="amber">SYNTHETIC TEST FIXTURE</StatusBadge>
                  )}
                </div>
                <p className="font-mono text-[11px] text-amber-100/75">
                  War Realm: {activeWar ? `${activeWar.name} (#${activeWar.id})` : 'Connecting...'} ·{' '}
                  {intelligenceReport
                    ? `${intelligenceReport.total_remaining_attacks} Attacks / ${intelligenceReport.total_target_attack_slots} Slots`
                    : 'Awaiting telemetry'}
                </p>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2.5">
              {/* Quick Resource Pills */}
              {intelligenceReport && (
                <div className="hidden items-center gap-2 md:flex">
                  <span className="rounded-lg border border-amber-400/45 bg-black/40 px-2.5 py-1 font-mono text-[11px] text-amber-200">
                    Pairs {intelligenceReport.assessed_active_pairs}/{intelligenceReport.total_possible_active_pairs}
                  </span>
                  <span className="rounded-lg border border-emerald-400/45 bg-black/40 px-2.5 py-1 font-mono text-[11px] text-emerald-200">
                    {intelligenceReport.active_attackers} Attackers
                  </span>
                </div>
              )}

              <label className="sr-only" htmlFor="active-war-selector">
                Active War
              </label>
              <select
                id="active-war-selector"
                value={activeWarId ?? ''}
                onChange={(e) => {
                  const id = Number(e.target.value);
                  if (id > 0) setActiveWarId(id);
                }}
                className="rounded-lg border-2 border-amber-500/45 bg-[#121e16] px-3 py-1.5 font-mono text-xs text-amber-100 focus:border-amber-300 focus:outline-none"
              >
                {wars.map((w) => (
                  <option key={w.id} value={w.id}>
                    #{w.id} · {w.name} {w.is_synthetic_fixture ? '[SYNTHETIC]' : ''}
                  </option>
                ))}
              </select>

              <GameButton
                tone="stone"
                size="sm"
                loading={isLoading}
                onClick={() => void refreshAll(activeWarId ?? undefined)}
                icon={<RefreshCw className="h-3.5 w-3.5" />}
              >
                Sync
              </GameButton>
            </div>
          </div>
        </header>

        <main id="main-content" tabIndex={-1} className="tactical-grid-bg flex-1 p-4 focus:outline-none sm:p-6">
          <div className="mx-auto max-w-7xl space-y-6">
            <ErrorBanner message={errorMessage} onDismiss={clearError} />
            {children}
          </div>
        </main>
      </div>
    </div>
  );
}
