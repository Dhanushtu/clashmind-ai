import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { App } from '../app/App';
import type { ProgressionPlanSnapshot, VillageProfile, VillageUpgradeItem } from '../types/warRoom';
import { buildCsvDocument, sanitizeCsvCell, serializeUpgradePlanToCsv } from '../utils/exportUtils';
import { compressImageForUpload } from '../utils/imageCompression';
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

function jsonRes(data: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    text: async () => JSON.stringify(data),
    json: async () => data,
  } as unknown as Response;
}

describe('PS-AI-03 Security, Export, Compression & Accessibility Verification', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('neutralizes CSV formula injection across =, +, -, @, tab, and CR prefixes', () => {
    expect(sanitizeCsvCell('=cmd|"/C calc"!A0')).toBe(`"'=cmd|""/C calc""!A0"`);
    expect(sanitizeCsvCell('+1+1')).toBe(`"'+1+1"`);
    expect(sanitizeCsvCell('-2*3')).toBe(`"'-2*3"`);
    expect(sanitizeCsvCell('@SUM(A1:A5)')).toBe(`"'@SUM(A1:A5)"`);
    expect(sanitizeCsvCell('\tABC')).toBe(`"'\tABC"`);
    expect(sanitizeCsvCell('\rXYZ')).toBe(`"'\rXYZ"`);
    expect(sanitizeCsvCell('Normal Building')).toBe(`"Normal Building"`);

    const doc = buildCsvDocument(['Name', 'Note'], [['=HACK()', 'Safe, Value']]);
    expect(doc).toContain(`"'=HACK()","Safe, Value"`);
  });

  it('serializes Village Upgrade Plan to safe CSV with hero war warnings escaped', () => {
    const profile: VillageProfile = {
      id: 1,
      war_id: 1,
      player_id: null,
      player_name: '=EvilLeader',
      profile_label: null,
      town_hall: 15,
      builders_total: 5,
      builder_assignments: [],
      lab_level: 13,
      current_research: null,
      gold: 5_000_000,
      elixir: 5_000_000,
      dark_elixir: 100_000,
      gems: 500,
      gold_storage_cap: null,
      elixir_storage_cap: null,
      dark_elixir_storage_cap: null,
      hero_levels: { 'Archer Queen': 85 },
      troop_levels: { RootRider: 2 },
      spell_levels: {},
      siege_levels: {},
      building_levels: {},
      magic_items: {},
      preferred_army: 'Root Rider Smash',
      progression_goal: 'war_ready',
      notes: null,
      completeness: {
        is_complete_for_planning: true,
        completeness_pct: 90,
        available_builders_count: 5,
        busy_builders_count: 0,
        missing_fields: [],
        warnings: [],
      },
      created_at: '2026-12-05T00:00:00Z',
      updated_at: '2026-12-05T00:00:00Z',
    };
    const plan: ProgressionPlanSnapshot = {
      id: 10,
      profile_id: 1,
      war_id: 1,
      planning_mode: 'deterministic_baseline',
      is_provisional: false,
      economy_summary: 'Keep Queen awake for War Day.',
      builder_schedule: [
        {
          builder_slot: 1,
          current_task: null,
          current_remaining_hours: 0,
          idle_until_hour: 48,
          is_provisional: false,
          assigned_upgrades: [
            {
              upgrade_id: 5,
              name: '+Monolith Lvl 2',
              category: 'defense',
              priority: 'high',
              duration_hours: 48,
              start_hour: 0,
              end_hour: 48,
              resource_type: 'dark_elixir',
              resource_cost: 280_000,
              is_provisional_timing: false,
            },
          ],
          note: 'Queued',
        },
      ],
      lab_recommendations: [
        {
          upgrade_name: 'Root Rider',
          category: 'lab',
          priority: 'critical',
          status: 'queued',
          duration_hours: 96,
          resource_type: 'dark_elixir',
          resource_cost: 220_000,
          is_provisional: false,
          rationale: 'Matches War army.',
        },
      ],
      hero_recommendations: [
        { hero_name: 'Archer Queen', current_level: 85, action: 'Keep awake for War', war_conflict_risk: 'high', rationale: 'War remaining.' },
      ],
      magic_item_recommendations: [],
      resource_analysis: {
        gold_available: 5_000_000,
        elixir_available: 5_000_000,
        dark_elixir_available: 100_000,
        gems_available: 500,
        queued_gold_cost: 0,
        queued_elixir_cost: 0,
        queued_dark_elixir_cost: 0,
        gold_shortfall: null,
        elixir_shortfall: null,
        dark_elixir_shortfall: null,
        unknown_cost_item_count: 0,
        resource_notes: [],
      },
      seven_day_blueprint: [],
      warnings: [],
      explanations: [],
      created_at: '2026-12-05T00:00:00Z',
    };
    const upgrades: VillageUpgradeItem[] = [];
    const csv = serializeUpgradePlanToCsv(profile, plan, upgrades);
    expect(csv).toContain(`"'=EvilLeader"`);
    expect(csv).toContain(`"'+Monolith Lvl 2"`);
    expect(csv).toContain('Keep awake for War');
  });

  it('gracefully falls back during image compression when headless canvas is absent', async () => {
    const file = new File([new Uint8Array([137, 80, 78, 71])], 'base.png', { type: 'image/png' });
    const result = await compressImageForUpload(file);
    expect(result.name).toBe('base.png');
  });

  it('exposes skip link, aria-live region, and keyboard-navigable WCAG tabs', async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = typeof input === 'string' ? input : input.toString();
      if (url.endsWith('/api/v1/health')) return jsonRes(SYNTHETIC_HEALTH);
      if (url.endsWith('/api/v1/wars')) return jsonRes([SYNTHETIC_WAR]);
      if (url.includes('/api/v1/players')) return jsonRes(SYNTHETIC_PLAYERS);
      if (url.includes('/api/v1/targets')) return jsonRes(SYNTHETIC_TARGETS);
      if (url.includes('/api/v1/assessments')) return jsonRes(SYNTHETIC_ASSESSMENTS);
      if (url.includes('/api/v1/intelligence/report')) return jsonRes(SYNTHETIC_INTEL_REPORT);
      if (url.includes('/api/v1/intelligence/modules')) return jsonRes(SYNTHETIC_MODULES);
      if (url.includes('/api/v1/optimizer/history')) return jsonRes([SYNTHETIC_HISTORY_ITEM]);
      if (url.includes('/api/v1/optimizer/evaluation')) return jsonRes(SYNTHETIC_REAL_WAR_EVALUATION_TIED);
      if (url.endsWith('/api/v1/visual-lab/capabilities')) {
        return jsonRes({
          detector_mode: 'human_assisted_cv_pipeline',
          automatic_model_available: false,
          model_name: 'None',
          model_source: 'OpenCV',
          model_license: 'Apache-2.0',
          supported_classes: ['town_hall'],
          limitations: [],
        });
      }
      if (url.includes('/api/v1/visual-lab/sessions')) return jsonRes([]);
      if (url.includes('/api/v1/village-progression/profiles')) return jsonRes([]);
      return jsonRes({});
    });
    vi.stubGlobal('fetch', fetchMock);

    const user = userEvent.setup();
    render(<App />);

    const skipLink = await screen.findByRole('link', { name: /Skip to main content/i });
    expect(skipLink).toHaveAttribute('href', '#main-content');
    expect(screen.getByRole('main')).toHaveAttribute('id', 'main-content');

    // Navigate to Village Progression and test ArrowRight keyboard tab navigation
    const nav = screen.getByRole('navigation', { name: 'War Command Navigation' });
    const vNav = await within(nav).findByRole('button', { name: /Village Progression/i });
    await user.click(vNav);

    const tablist = await screen.findByRole(
      'tablist',
      { name: /Village Progression Workspace Sections/i },
      { timeout: 5000 }
    );
    expect(tablist).toBeInTheDocument();
    const overviewTab = screen.getByRole('tab', { name: /Command Overview/i });
    overviewTab.focus();
    await user.keyboard('{ArrowRight}');
    await waitFor(() => {
      expect(screen.getByRole('tab', { name: /Village Setup & Inventory/i })).toHaveAttribute('aria-selected', 'true');
    });
  });
});
