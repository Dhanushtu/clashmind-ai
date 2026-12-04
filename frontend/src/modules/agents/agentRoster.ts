import type { ScreenId } from '../../types/warRoom';

export type AgentId =
  | 'intelligence'
  | 'war_allocation'
  | 'scout'
  | 'battle_tactician'
  | 'red_team'
  | 'critic'
  | 'economy'
  | 'memory'
  | 'chief_reviewer';

export type AgentExecutionStatus = 'IDLE' | 'WORKING' | 'COMPLETED' | 'ERROR' | 'UNAVAILABLE';

export interface AgentStaticProfile {
  id: AgentId;
  name: string;
  archetypeTitle: string;
  moduleId: 'module_1' | 'module_2' | 'module_3' | 'command';
  moduleLabel: string;
  portraitPath: string;
  primaryColorHex: string;
  frameClass: string;
  badgeTone: 'blue' | 'amber' | 'green' | 'purple' | 'red' | 'cyan' | 'emerald' | 'teal' | 'gold';
  shortDescription: string;
  responsibilities: string[];
  primaryScreen: ScreenId;
  actionLabel: string;
  isChief?: boolean;
}

export interface AgentRuntimeState {
  profile: AgentStaticProfile;
  status: AgentExecutionStatus;
  statusReason: string;
  latestOutput: string | null;
  lastUpdatedAt: string | null;
  errorDetail: string | null;
}

export const AGENT_ROSTER: readonly AgentStaticProfile[] = [
  {
    id: 'chief_reviewer',
    name: 'Chief Reviewer',
    archetypeTitle: 'Grand Sovereign War Commander',
    moduleId: 'command',
    moduleLabel: 'Council Leader (Modules 1–3)',
    portraitPath: '/assets/agents/chief-reviewer.png',
    primaryColorHex: '#f5b942',
    frameClass: 'border-amber-400 shadow-[0_0_24px_rgba(245,185,66,0.35)]',
    badgeTone: 'gold',
    shortDescription:
      'Commands all nine agents, reconciles conflicts across modules, and issues command-level verdicts.',
    responsibilities: [
      'Review analytical results across Modules 1, 2, and 3.',
      'Surface cross-agent contradictions and unresolved data gaps.',
      'Enforce deterministic validation before endorsing any war plan.',
      'Deliver final command-level strategic oversight.',
    ],
    primaryScreen: 'agent-council',
    actionLabel: 'Inspect Council Command',
    isChief: true,
  },
  {
    id: 'intelligence',
    name: 'Intelligence Agent',
    archetypeTitle: 'Royal Strategist & Commander',
    moduleId: 'module_1',
    moduleLabel: 'Module 1 // War Intelligence',
    portraitPath: '/assets/agents/intelligence-agent.png',
    primaryColorHex: '#38bdf8',
    frameClass: 'border-sky-400/80',
    badgeTone: 'blue',
    shortDescription:
      'Audits clan roster strength, enemy map slots, assessment coverage gaps, and War Room readiness.',
    responsibilities: [
      'Analyze verified War, Player, and Enemy Target states.',
      'Detect missing compatibility assessments without fabrication.',
      'Compute deterministic War Intelligence coverage telemetry.',
    ],
    primaryScreen: 'command-center',
    actionLabel: 'Open War Intelligence',
  },
  {
    id: 'war_allocation',
    name: 'War Allocation Agent',
    archetypeTitle: 'Armored Tactical Vanguard',
    moduleId: 'module_1',
    moduleLabel: 'Module 1 // Allocation Optimizer',
    portraitPath: '/assets/agents/war-allocation-agent.png',
    primaryColorHex: '#fb923c',
    frameClass: 'border-orange-400/80',
    badgeTone: 'amber',
    shortDescription:
      'Solves global attack assignments via Google OR-Tools CP-SAT and benchmarks against Greedy.',
    responsibilities: [
      'Enforce exact remaining attack & target capacity constraints.',
      'Maximize global verified war utility via OR-Tools CP-SAT.',
      'Compare optimal allocations againstGreedy baseline & expose explainability.',
    ],
    primaryScreen: 'optimizer',
    actionLabel: 'Open War Optimizer',
  },
  {
    id: 'scout',
    name: 'Scout Agent',
    archetypeTitle: 'Woodland Reconnaissance Ranger',
    moduleId: 'module_2',
    moduleLabel: 'Module 2 // Visual Vision & Threat',
    portraitPath: '/assets/agents/scout-agent.png',
    primaryColorHex: '#4ade80',
    frameClass: 'border-emerald-400/80',
    badgeTone: 'green',
    shortDescription:
      'Processes base screenshots/video keyframes honestly with OpenCV and maps verified defensive threat ranges.',
    responsibilities: [
      'Validate binary PNG/JPG/WEBP screenshots and MP4/WEBM videos.',
      'Extract normalized ROI proposals without fabricating building classes.',
      'Persist user-confirmed layouts separately from raw CV proposals.',
      'Compute defensive & Clan Castle range geometry from confirmed bases.',
    ],
    primaryScreen: 'scout-intelligence',
    actionLabel: 'Open Scout Intelligence',
  },
  {
    id: 'battle_tactician',
    name: 'Battle Tactician',
    archetypeTitle: 'Arcane War Wizard',
    moduleId: 'module_2',
    moduleLabel: 'Module 2 // Attack Synthesis',
    portraitPath: '/assets/agents/battle-tactician.png',
    primaryColorHex: '#a78bfa',
    frameClass: 'border-purple-400/80',
    badgeTone: 'purple',
    shortDescription:
      'Generates competing grounded attack blueprints strictly bounded by the player’s actual army inventory.',
    responsibilities: [
      'Validate troop, hero, spell, and siege capabilities supplied by player.',
      'Propose competing entry points, funnel plans, and deployment stages.',
      'Schedule relative spell timing windows tied to core threat encounters.',
    ],
    primaryScreen: 'battle-tactician',
    actionLabel: 'Open Battle Tactician',
  },
  {
    id: 'red_team',
    name: 'Red Team Agent',
    archetypeTitle: 'Crimson Challenger Dark Knight',
    moduleId: 'module_2',
    moduleLabel: 'Module 2 // Adversarial Stress Test',
    portraitPath: '/assets/agents/red-team-agent.png',
    primaryColorHex: '#f87171',
    frameClass: 'border-rose-500/80',
    badgeTone: 'red',
    shortDescription:
      'Stress-tests entry angles, high-DPS overlaps, pathing bottlenecks, and inferred trap corridors.',
    responsibilities: [
      'Challenge funnel assumptions and risky anti-air/ground paths.',
      'Flag critical overlap intersections and missing spell mitigations.',
      'Classify inferred traps honestly as PREDICTED_TRAP_ZONE or UNKNOWN.',
    ],
    primaryScreen: 'red-team-critic',
    actionLabel: 'Inspect Red Team Challenges',
  },
  {
    id: 'critic',
    name: 'Critic Agent',
    archetypeTitle: 'Silver Arcane Magistrate',
    moduleId: 'module_2',
    moduleLabel: 'Module 2 // Verification Judge',
    portraitPath: '/assets/agents/critic-agent.png',
    primaryColorHex: '#67e8f9',
    frameClass: 'border-cyan-400/80',
    badgeTone: 'cyan',
    shortDescription:
      'Audits Tactician and Red Team claims for contradictions before forwarding plans to the Deterministic Validator.',
    responsibilities: [
      'Verify proposed coordinates and troops against confirmed inputs.',
      'Detect unsupported claims or false confirmed-trap assertions.',
      'Issue independent accept, revise, or reject verification verdicts.',
    ],
    primaryScreen: 'red-team-critic',
    actionLabel: 'Inspect Critic Review',
  },
  {
    id: 'economy',
    name: 'Economy Agent',
    archetypeTitle: 'Master Village Artisan',
    moduleId: 'module_3',
    moduleLabel: 'Module 3 // Economy & 7-Day Blueprint',
    portraitPath: '/assets/agents/economy-agent.png',
    primaryColorHex: '#34d399',
    frameClass: 'border-emerald-500/70',
    badgeTone: 'emerald',
    shortDescription:
      'Optimizes non-overlapping builder slots, Lab priorities, hero downtime, resource shortfalls, owned Magic Items, and 7-day blueprints.',
    responsibilities: [
      'Schedule non-overlapping Builder slots aligned with player priorities.',
      'Align Laboratory & Hero progression without fabricating unentered levels.',
      'Evaluate owned-only Magic Items with explicit opportunity costs.',
    ],
    primaryScreen: 'village-progression',
    actionLabel: 'Open Village Progression',
  },
  {
    id: 'memory',
    name: 'Memory Agent',
    archetypeTitle: 'Royal Archive Librarian',
    moduleId: 'module_3',
    moduleLabel: 'Module 3 // 9-Category Strategic Archive',
    portraitPath: '/assets/agents/memory-agent.png',
    primaryColorHex: '#2dd4bf',
    frameClass: 'border-teal-400/75',
    badgeTone: 'teal',
    shortDescription:
      'Indexes cross-module history across 9 categories, strictly separates user-confirmed outcomes from AI proposals, and blocks secrets.',
    responsibilities: [
      'Preserve structured records across War, Strategy, Outcome, and Upgrade history.',
      'Separate observed battle outcomes from proposed Module 1 & 2 plans.',
      'Support user inspection, correction, and deterministic pattern extraction.',
    ],
    primaryScreen: 'village-progression',
    actionLabel: 'Open Memory Archive',
  },
];
