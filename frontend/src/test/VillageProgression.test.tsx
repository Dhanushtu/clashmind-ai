import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { App } from '../app/App';
import {
  SYNTHETIC_ASSESSMENTS,
  SYNTHETIC_HEALTH,
  SYNTHETIC_HISTORY_ITEM,
  SYNTHETIC_INTEL_REPORT,
  SYNTHETIC_MODULES,
  SYNTHETIC_PLAYERS,
  SYNTHETIC_REAL_WAR_EVALUATION_TIED,
  SYNTHETIC_TARGETS,
  SYNTHETIC_WAR,
} from './fixtures';
import type { VillageWorkspaceDetail } from '../types/warRoom';

function jsonRes(body: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    text: async () => JSON.stringify(body),
    json: async () => body,
  } as unknown as Response;
}

function buildInitialWorkspace(): VillageWorkspaceDetail {
  const now = '2026-12-05T10:00:00Z';
  return {
    profile: {
      id: 1,
      war_id: SYNTHETIC_WAR.id,
      player_id: SYNTHETIC_PLAYERS[0].id,
      player_name: 'ChiefKael',
      profile_label: 'Main TH13',
      town_hall: 13,
      builders_total: 5,
      builder_assignments: [
        {
          builder_slot: 1,
          task_name: 'Scattershot',
          category: 'defense',
          remaining_hours: 18,
          is_timer_known: true,
        },
      ],
      lab_level: 11,
      current_research: {
        name: 'Balloon',
        category: 'troop',
        remaining_hours: 30,
        is_timer_known: true,
      },
      gold: 4_000_000,
      elixir: 5_500_000,
      dark_elixir: 110_000,
      gems: 640,
      gold_storage_cap: 18_000_000,
      elixir_storage_cap: 18_000_000,
      dark_elixir_storage_cap: 300_000,
      hero_levels: { 'Archer Queen': 72, 'Barbarian King': 68 },
      troop_levels: { Balloon: 9, 'Lava Hound': 6 },
      spell_levels: { 'Rage Spell': 6 },
      siege_levels: { 'Battle Blimp': 4 },
      building_levels: { 'Clan Castle': 9 },
      magic_items: { 'Book of Fighting': 1, 'Book of Heroes': 1 },
      preferred_army: 'Queen Charge LaLo',
      progression_goal: 'war_ready',
      notes: null,
      completeness: {
        is_complete_for_planning: true,
        completeness_pct: 100,
        available_builders_count: 4,
        busy_builders_count: 1,
        missing_fields: [],
        warnings: [],
      },
      created_at: now,
      updated_at: now,
    },
    linked_war_summary: {
      war_id: SYNTHETIC_WAR.id,
      war_name: SYNTHETIC_WAR.name,
      total_remaining_attacks: 4,
    },
    linked_visual_session_summary: {
      present: true,
      session_id: 10,
      title: 'Enemy #1 Visual',
    },
    resource_snapshots: [],
    upgrade_items: [
      {
        id: 101,
        profile_id: 1,
        name: 'Archer Queen',
        category: 'hero',
        from_level: 72,
        to_level: 73,
        duration_hours: 120,
        resource_type: 'dark_elixir',
        resource_cost: 165_000,
        priority: 'critical',
        status: 'queued',
        builder_slot: null,
        notes: null,
        created_at: now,
        updated_at: now,
      },
    ],
    latest_plan: null,
    latest_chief_report: null,
    latest_orchestration: null,
    memory_records: [
      {
        id: 501,
        memory_uid: 'MEM-0001',
        profile_id: 1,
        war_id: SYNTHETIC_WAR.id,
        visual_session_id: null,
        category: 'USER_PREFERENCES',
        title: 'Preferred Army: Queen Charge LaLo',
        source: 'village_profile_input',
        verification_status: 'USER_CONFIRMED_FACT',
        confidence: 1,
        content: { preferred_army: 'Queen Charge LaLo' },
        user_corrected: false,
        correction_note: null,
        created_at: now,
        updated_at: now,
      },
    ],
    memory_patterns: {
      total_records: 1,
      category_counts: {
        WAR_HISTORY: 0,
        ATTACK_STRATEGIES: 0,
        ARMY_CONFIGURATIONS: 0,
        BASE_ANALYSIS: 0,
        USER_CONFIRMED_OUTCOMES: 0,
        VILLAGE_PROGRESSION: 0,
        UPGRADE_HISTORY: 0,
        USER_PREFERENCES: 1,
        AGENT_DECISIONS: 0,
      },
      verified_outcome_count: 0,
      ai_proposal_only_count: 0,
      inferred_preferred_armies: ['Queen Charge LaLo'],
      repeated_risk_warnings: [],
      completed_upgrades_count: 0,
      notes: ['Zero USER_CONFIRMED_OUTCOMES recorded yet.'],
    },
  };
}

describe('Module 3 — Chief Command & Village Progression UI', () => {
  let wsRef: { data: VillageWorkspaceDetail };

  beforeEach(() => {
    vi.restoreAllMocks();
    wsRef = { data: buildInitialWorkspace() };

    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
      const url = typeof input === 'string' ? input : input.toString();
      const method = init?.method ?? 'GET';

      if (url.endsWith('/health')) return jsonRes(SYNTHETIC_HEALTH);
      if (url.includes('/intelligence/modules')) {
        return jsonRes([
          SYNTHETIC_MODULES[0],
          { ...SYNTHETIC_MODULES[1], implemented: true },
          { ...SYNTHETIC_MODULES[2], implemented: true, status_note: 'Module 3 Active' },
        ]);
      }
      if (url.includes('/wars')) return jsonRes([SYNTHETIC_WAR]);
      if (url.includes('/players')) return jsonRes(SYNTHETIC_PLAYERS);
      if (url.includes('/targets')) return jsonRes(SYNTHETIC_TARGETS);
      if (url.includes('/assessments')) return jsonRes(SYNTHETIC_ASSESSMENTS);
      if (url.includes('/intelligence/report')) return jsonRes(SYNTHETIC_INTEL_REPORT);
      if (url.includes('/optimizer/history')) return jsonRes([SYNTHETIC_HISTORY_ITEM]);
      if (url.includes('/optimizer/evaluation')) return jsonRes(SYNTHETIC_REAL_WAR_EVALUATION_TIED);
      if (url.includes('/visual-lab/sessions')) return jsonRes([]);

      if (url.endsWith('/village-progression/profiles') && method === 'GET') {
        return jsonRes([wsRef.data.profile]);
      }
      if (url.endsWith('/village-progression/profiles/1/workspace')) {
        return jsonRes(wsRef.data);
      }
      if (url.endsWith('/village-progression/upgrades') && method === 'POST') {
        const body = JSON.parse(String(init?.body ?? '{}'));
        const item = {
          id: 202,
          profile_id: 1,
          name: body.name,
          category: body.category,
          from_level: body.from_level ?? null,
          to_level: body.to_level ?? null,
          duration_hours: body.duration_hours ?? null,
          resource_type: body.resource_type ?? 'unknown',
          resource_cost: body.resource_cost ?? null,
          priority: body.priority ?? 'high',
          status: body.status ?? 'queued',
          builder_slot: body.builder_slot ?? null,
          notes: null,
          created_at: '2026-12-05T10:01:00Z',
          updated_at: '2026-12-05T10:01:00Z',
        };
        wsRef.data = { ...wsRef.data, upgrade_items: [...wsRef.data.upgrade_items, item] };
        return jsonRes(item, 201);
      }
      if (url.endsWith('/village-progression/memories') && method === 'POST') {
        const body = JSON.parse(String(init?.body ?? '{}'));
        if (String(body.title).toLowerCase().includes('secret') || JSON.stringify(body.content).includes('AIza')) {
          return jsonRes({ error: { message: 'Sensitive credential material is forbidden in Memory records.' } }, 422);
        }
        const rec = {
          id: 502,
          memory_uid: 'MEM-0002',
          profile_id: 1,
          war_id: SYNTHETIC_WAR.id,
          visual_session_id: null,
          category: body.category,
          title: body.title,
          source: 'user_input',
          verification_status: body.verification_status ?? 'OBSERVED_OUTCOME',
          confidence: 1,
          content: body.content ?? {},
          user_corrected: false,
          correction_note: null,
          created_at: '2026-12-05T10:02:00Z',
          updated_at: '2026-12-05T10:02:00Z',
        };
        wsRef.data = {
          ...wsRef.data,
          memory_records: [rec, ...wsRef.data.memory_records],
          memory_patterns: {
            ...wsRef.data.memory_patterns,
            total_records: wsRef.data.memory_records.length + 1,
            verified_outcome_count:
              body.category === 'USER_CONFIRMED_OUTCOMES'
                ? wsRef.data.memory_patterns.verified_outcome_count + 1
                : wsRef.data.memory_patterns.verified_outcome_count,
          },
        };
        return jsonRes(rec, 201);
      }
      if (url.includes('/village-progression/memories/') && method === 'PATCH') {
        const body = JSON.parse(String(init?.body ?? '{}'));
        wsRef.data = {
          ...wsRef.data,
          memory_records: wsRef.data.memory_records.map((m) =>
            m.id === 501
              ? {
                  ...m,
                  title: body.title ?? m.title,
                  user_corrected: true,
                  correction_note: body.correction_note ?? 'Corrected',
                }
              : m
          ),
        };
        return jsonRes(wsRef.data.memory_records.find((m) => m.id === 501));
      }
      if (url.endsWith('/village-progression/orchestrate') && method === 'POST') {
        const plan = {
          id: 90,
          profile_id: 1,
          war_id: SYNTHETIC_WAR.id,
          planning_mode: 'deterministic_economy_engine',
          is_provisional: false,
          economy_summary: 'TH13 Economy Plan (war_ready): 1 queued builder upgrade across 5 slots.',
          builder_schedule: [
            {
              builder_slot: 1,
              current_task: 'Scattershot',
              current_remaining_hours: 18,
              assigned_upgrades: [],
              idle_until_hour: 18,
              is_provisional: false,
              note: 'Occupied until 18h.',
            },
            {
              builder_slot: 2,
              current_task: null,
              current_remaining_hours: null,
              assigned_upgrades: [
                {
                  upgrade_id: 101,
                  name: 'Archer Queen',
                  category: 'hero' as const,
                  priority: 'critical' as const,
                  start_hour: 0,
                  end_hour: 120,
                  duration_hours: 120,
                  resource_type: 'dark_elixir' as const,
                  resource_cost: 165000,
                  is_provisional_timing: false,
                },
              ],
              idle_until_hour: 120,
              is_provisional: false,
              note: 'Sequential non-overlapping schedule for 1 upgrade.',
            },
          ],
          lab_recommendations: [
            {
              upgrade_name: 'Balloon',
              category: 'troop',
              priority: 'critical' as const,
              rationale: 'Currently active in Laboratory (30h remaining).',
              status: 'in_progress',
              duration_hours: 30,
              resource_cost: null,
              resource_type: 'elixir' as const,
              is_provisional: false,
            },
          ],
          hero_recommendations: [
            {
              hero_name: 'Archer Queen',
              current_level: 72,
              action: 'Queued -> target level 73',
              war_conflict_risk: 'high' as const,
              rationale: 'Active war offense still requires Archer Queen.',
            },
          ],
          resource_analysis: {
            gold_available: 4000000,
            elixir_available: 5500000,
            dark_elixir_available: 110000,
            gems_available: 640,
            queued_gold_cost: 0,
            queued_elixir_cost: 0,
            queued_dark_elixir_cost: 165000,
            gold_shortfall: 0,
            elixir_shortfall: 0,
            dark_elixir_shortfall: 55000,
            unknown_cost_item_count: 0,
            resource_notes: ['Dark Elixir deficit for current queue: 55,000 Dark Elixir.'],
          },
          magic_item_recommendations: [
            {
              item_name: 'Book of Heroes',
              owned_count: 1,
              verdict: 'USE_NOW' as const,
              target_upgrade: 'Archer Queen',
              opportunity_cost_note: 'Removes hero downtime and clears active War conflict.',
            },
          ],
          seven_day_blueprint: [1, 2, 3, 4, 5, 6, 7].map((day) => ({
            day_number: day,
            focus: day === 1 ? 'Launch Priority Schedule & Clear Conflicts' : 'Steady Timer Progression',
            builder_actions: day === 1 ? ['B2: Start Archer Queen (critical, 120h)'] : ['Continue active builder timers'],
            lab_action: 'Balloon (in_progress)',
            resource_expectation: day === 1 ? 'Deficits: DE -55,000' : 'Farm Dark Elixir',
            is_provisional: false,
            missing_inputs: [],
          })),
          warnings: [],
          explanations: ['Owned Magic Items only evaluated.'],
          created_at: '2026-12-05T10:03:00Z',
        };
        const chief = {
          id: 95,
          profile_id: 1,
          war_id: SYNTHETIC_WAR.id,
          visual_session_id: 10,
          progression_plan_id: 90,
          overall_verdict: 'CONFLICTS_DETECTED' as const,
          executive_summary: 'Chief Verdict [CONFLICTS_DETECTED]: Audited 3 active module(s); found 1 conflict(s).',
          cross_module_inputs: {
            module_1: { present: true, war_id: SYNTHETIC_WAR.id },
            module_2: { present: true, session_id: 10 },
            module_3: { present: true, profile_id: 1 },
          },
          conflicts_detected: [
            {
              conflict_id: 'hero_war_conflict_101',
              severity: 'high' as const,
              modules_involved: ['module_3', 'module_1', 'module_2'],
              title: 'Hero Upgrade Conflicts With War Offense: Archer Queen',
              description: 'Putting Archer Queen down clashes with remaining War attacks.',
              evidence: ['Module 1 linked player has 2 attacks remaining.', 'Module 3 Archer Queen queued.'],
            },
          ],
          unsupported_claims: ['Module 2 strategies lack confirmed battle outcomes in Memory.'],
          missing_information: [],
          tradeoffs: [
            {
              topic: 'Hero Upgrade Tempo vs Immediate Clan War Strength',
              short_term_impact: 'Lower War 3-star consistency.',
              long_term_impact: 'Faster Hero max milestone.',
              recommended_balance: 'Use owned Book of Heroes or delay until War attacks finish.',
            },
          ],
          recommendations: [
            {
              priority: 'critical' as const,
              action: 'Resolve Archer Queen timing conflict before starting timer.',
              rationale: 'Preserves War attack reliability.',
              owner_agent: 'player_chief' as const,
            },
          ],
          decisions_requiring_approval: [
            {
              decision_id: 'approve_hero_downtime_101',
              prompt: 'Confirm timing for Archer Queen upgrade (queued)',
              options: ['Delay hero upgrade until War attacks finish', 'Use owned Book of Heroes'],
              default_safe_choice: 'Delay hero upgrade until War attacks finish',
              reason: 'Prevents degraded War hit rate.',
            },
          ],
          confidence: 0.86,
          created_at: '2026-12-05T10:03:00Z',
        };
        const orchRun = {
          id: 300,
          profile_id: 1,
          war_id: SYNTHETIC_WAR.id,
          visual_session_id: 10,
          status: 'NEEDS_USER_APPROVAL',
          progression_plan_id: 90,
          chief_report_id: 95,
          pipeline_stages: [
            'VILLAGE_PROFILE',
            'MEMORY_AGENT',
            'ECONOMY_AGENT',
            'RESOURCE_AND_PROGRESSION_VALIDATION',
            'CHIEF_REVIEWER',
            'VILLAGE_PROGRESSION_BLUEPRINT',
          ],
          agent_outputs: [
            {
              agent_id: 'economy_agent',
              task: 'Optimize Builder, Lab, Hero, Resources & 7-Day Plan.',
              input_references: ['village_profile:1'],
              findings: ['Scheduled Archer Queen on Builder Slot #2'],
              evidence: ['5 builders checked'],
              recommendations: ['Farm 55,000 Dark Elixir'],
              confidence: 1,
              warnings: [],
              execution_status: 'COMPLETED' as const,
            },
            {
              agent_id: 'chief_reviewer',
              task: 'Cross-module conflict review.',
              input_references: ['war_id:1', 'visual_session:10', 'village_profile:1'],
              findings: ['[HIGH] Hero Upgrade Conflicts With War Offense: Archer Queen'],
              evidence: ['Module 1 remaining attacks > 0'],
              recommendations: ['Use owned Book of Heroes or delay'],
              confidence: 0.86,
              warnings: [],
              execution_status: 'NEEDS_USER_APPROVAL' as const,
            },
          ],
          created_at: '2026-12-05T10:03:00Z',
        };
        wsRef.data = {
          ...wsRef.data,
          latest_plan: plan,
          latest_chief_report: chief,
          latest_orchestration: orchRun,
        };
        return jsonRes(orchRun, 201);
      }

      return jsonRes({});
    });
  });

  it(
    'orchestrates Economy Builder schedule, Owned Magic Items, 7-day blueprint, and Cross-Module Chief Reviewer',
    async () => {
      const user = userEvent.setup();
      render(<App />);

      await waitFor(() =>
        expect(screen.getByText(/Deterministic intelligence processing/i)).toBeInTheDocument()
      );

      const nav = screen.getByRole('navigation', { name: 'War Command Navigation' });
      await user.click(within(nav).getByRole('button', { name: /Village Progression/i }));

      await waitFor(
        () => expect(screen.getByText(/Village Citadel Overview — ChiefKael \(TH13\)/i)).toBeInTheDocument(),
        { timeout: 5000 }
      );

      // Run Full 6-Stage Command Pipeline
      await user.click(screen.getByRole('button', { name: /Orchestrate Chief Command/i }));

      await waitFor(() =>
        expect(screen.getByText(/Chief Verdict: CONFLICTS_DETECTED/i)).toBeInTheDocument()
      );
      expect(screen.getByText(/Day 7/)).toBeInTheDocument();

      // Switch to Economy & Builder Queue tab and add an upgrade
      await user.click(screen.getByRole('tab', { name: /Economy & Builder Queue/i }));
      await waitFor(() =>
        expect(screen.getByText(/Non-Overlapping Builder Schedule/i)).toBeInTheDocument()
      );
      expect(screen.getByText(/Book of Heroes \(x1\)/i)).toBeInTheDocument();
      expect(screen.getByText(/Shortfall: 55,000/i)).toBeInTheDocument();

      await user.type(screen.getByPlaceholderText(/Upgrade name/i), 'X-Bow');
      await user.click(screen.getByRole('button', { name: /Queue Upgrade/i }));
      await waitFor(() => expect(screen.getByText(/X-Bow \[QUEUED\]/i)).toBeInTheDocument());

      // Switch to Chief Reviewer & Pipeline tab: inspect cross-module conflicts, approval gates & pipeline trace
      await user.click(screen.getByRole('tab', { name: /Chief Reviewer & Pipeline/i }));
      await waitFor(() =>
        expect(
          screen.getAllByText(/Hero Upgrade Conflicts With War Offense: Archer Queen/i).length
        ).toBeGreaterThanOrEqual(1)
      );
      expect(screen.getByText(/Human Chief Decision Gates/i)).toBeInTheDocument();
      expect(screen.getByText(/Orchestrated Command Pipeline Run #300/i)).toBeInTheDocument();
    },
    15000
  );

  it(
    'manages 9-category Memory Agent archive, user correction, and blocks secret payloads',
    async () => {
      const user = userEvent.setup();
      render(<App />);

      await waitFor(() =>
        expect(screen.getByText(/Deterministic intelligence processing/i)).toBeInTheDocument()
      );

      const nav = screen.getByRole('navigation', { name: 'War Command Navigation' });
      await user.click(within(nav).getByRole('button', { name: /Village Progression/i }));

      await waitFor(
        () => expect(screen.getByText(/Village Citadel Overview — ChiefKael \(TH13\)/i)).toBeInTheDocument(),
        { timeout: 5000 }
      );

      // Switch to Memory Agent tab: verify 9 category pills, add outcome, inspect & correct
      await user.click(screen.getByRole('tab', { name: /Memory Agent \(9 Categories\)/i }));
      await waitFor(() => expect(screen.getByText(/USER_CONFIRMED_OUTCOMES \(0\)/i)).toBeInTheDocument());

      await user.type(screen.getByPlaceholderText(/CWL Day 2/i), 'War #1 Queen Charge 3-Star');
      await user.click(screen.getByRole('button', { name: /Save Memory Record/i }));
      await waitFor(() => expect(screen.getByText(/MEM-0002/i)).toBeInTheDocument());

      // Trigger Inspect & Correct on MEM-0001
      const correctButtons = screen.getAllByRole('button', { name: /Inspect \/ Correct/i });
      await user.click(correctButtons[correctButtons.length - 1]);
      await user.click(screen.getByRole('button', { name: /Save Correction/i }));
      await waitFor(() => expect(screen.getByText(/USER CORRECTED/i)).toBeInTheDocument());

      // Verify Secret Rejection error feedback surfaces cleanly
      await user.type(screen.getByPlaceholderText(/CWL Day 2/i), 'Secret Leak Attempt');
      await user.click(screen.getByRole('button', { name: /Save Memory Record/i }));
      await waitFor(() =>
        expect(
          screen.getAllByText(/Sensitive credential material is forbidden/i).length
        ).toBeGreaterThanOrEqual(1)
      );
    },
    15000
  );
});
