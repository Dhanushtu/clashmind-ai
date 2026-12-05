import { fireEvent, render, screen, waitFor } from '@testing-library/react';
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
import type { VisualSessionDetail } from '../types/warRoom';

function jsonRes(data: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    text: async () => JSON.stringify(data),
    json: async () => data,
  } as unknown as Response;
}

const BASE_CAPABILITIES = {
  detector_mode: 'human_assisted_cv_pipeline',
  automatic_model_available: false,
  model_name: 'None (Honest OpenCV ROI Proposer + Human Verification)',
  model_source: 'OpenCV built-in',
  model_license: 'Apache-2.0',
  supported_classes: ['town_hall', 'scattershot', 'inferno_tower', 'clan_castle', 'air_defense'],
  limitations: ['No trained multi-TH Clash of Clans weights bundled in workspace.'],
};

function makeSessionDetail(overrides?: Partial<VisualSessionDetail>): VisualSessionDetail {
  return {
    session: {
      id: 10,
      war_id: SYNTHETIC_WAR.id,
      enemy_target_id: SYNTHETIC_TARGETS[0].id,
      title: 'Target #1 Visual Scan',
      input_mode: 'screenshot',
      status: 'analyzed',
      detector_mode: 'human_assisted_cv_pipeline',
      automatic_model_available: false,
      llm_mode: 'deterministic_baseline',
      created_at: '2026-12-04T12:00:00Z',
      updated_at: '2026-12-04T12:00:00Z',
    },
    war_name: `${SYNTHETIC_WAR.name}`,
    target_label: `#1 ${SYNTHETIC_TARGETS[0].name}`,
    capabilities: BASE_CAPABILITIES,
    llm_status: {
      configured: false,
      mode: 'deterministic_baseline',
      model: null,
      note: 'Deterministic mode active',
    },
    active_media: {
      id: 1,
      session_id: 10,
      war_id: SYNTHETIC_WAR.id,
      media_type: 'image',
      file_uuid: 'abc123',
      original_filename: 'synthetic_base.png',
      mime_type: 'image/png',
      file_size_bytes: 20480,
      width: 640,
      height: 400,
      normalized_width: 640,
      normalized_height: 400,
      duration_seconds: null,
      fps: null,
      sha256_hex: 'deadbeef',
      processing_status: 'ready',
      error_message: null,
      telemetry_json: {},
      is_active: true,
      image_url: '/api/v1/visual-lab/sessions/10/media/1/file',
      created_at: '2026-12-04T12:00:00Z',
    },
    media_assets: [],
    extracted_frames: [],
    detections: [
      {
        id: 101,
        session_id: 10,
        war_id: SYNTHETIC_WAR.id,
        media_asset_id: 1,
        frame_id: null,
        building_class: 'unclassified_structure',
        label: 'Unclassified Salient ROI',
        bbox_x: 0.4,
        bbox_y: 0.4,
        bbox_w: 0.08,
        bbox_h: 0.08,
        center_x: 0.44,
        center_y: 0.44,
        confidence: 0.45,
        detection_source: 'opencv_roi_proposal',
        verification_status: 'needs_classification',
        is_manual_override: false,
        notes: null,
        provenance_tag: 'MISSING_INFORMATION',
        created_at: '2026-12-04T12:00:00Z',
        updated_at: '2026-12-04T12:00:00Z',
      },
      {
        id: 102,
        session_id: 10,
        war_id: SYNTHETIC_WAR.id,
        media_asset_id: 1,
        frame_id: null,
        building_class: 'scattershot',
        label: 'Scattershot',
        bbox_x: 0.32,
        bbox_y: 0.35,
        bbox_w: 0.07,
        bbox_h: 0.07,
        center_x: 0.355,
        center_y: 0.385,
        confidence: 1.0,
        detection_source: 'user_manual',
        verification_status: 'confirmed',
        is_manual_override: true,
        notes: 'Confirmed by player',
        provenance_tag: 'VERIFIED_INPUT',
        created_at: '2026-12-04T12:00:00Z',
        updated_at: '2026-12-04T12:00:00Z',
      },
    ],
    confirmed_layout: {
      id: 1,
      session_id: 10,
      war_id: SYNTHETIC_WAR.id,
      layout_version: 1,
      confirmed_by: 'player',
      detection_ids: [102],
      confirmed_buildings: [{ building_class: 'scattershot', detection_id: 102 }],
      created_at: '2026-12-04T12:00:00Z',
    },
    threat_map: {
      id: 1,
      session_id: 10,
      war_id: SYNTHETIC_WAR.id,
      mechanics_version: 'coc_home_village_2026.1',
      mechanics_source: 'Clash of Clans Wiki',
      coordinate_projection_note: 'Estimated 44x44 tile playfield scale',
      confirmed_building_count: 1,
      defense_summary: { counts_by_class: { scattershot: 1 } },
      coverage_zones: [
        {
          detection_id: 102,
          building_class: 'scattershot',
          label: 'Scattershot',
          center_x: 0.355,
          center_y: 0.385,
          min_range_tiles: 3,
          max_range_tiles: 10,
          normalized_min_radius: 0.068,
          normalized_max_radius: 0.227,
          target_type: 'ground_and_air',
          threat_weight: 9.5,
          provenance_tag: 'DERIVED_RESULT',
          estimation_note: 'Estimated 10.0-tile radius',
        },
      ],
      overlapping_zones: [],
      cc_range: {
        available: false,
        status: 'missing_cc',
        center_x: null,
        center_y: null,
        trigger_range_tiles: null,
        normalized_radius: null,
        provenance_tag: 'MISSING_INFORMATION',
        note: 'Clan Castle has not been detected or confirmed; trigger range is unavailable.',
      },
      candidate_entry_zones: [
        {
          zone_id: 'entry_1',
          compass_label: 'South-East (4-5 o\'clock)',
          entry_x: 0.8,
          entry_y: 0.76,
          estimated_pressure_score: 1.5,
          nearby_defenses: ['Scattershot'],
          rationale: 'Lowest outer perimeter threat.',
          provenance_tag: 'HYPOTHETICAL_SCENARIO',
        },
      ],
      dangerous_path_regions: [],
      missing_information: ['Clan Castle not confirmed on map; CC pull zone unknown.'],
      created_at: '2026-12-04T12:00:00Z',
    },
    army_config: {
      id: 1,
      session_id: 10,
      war_id: SYNTHETIC_WAR.id,
      troop_capacity_limit: 320,
      spell_capacity_limit: 11,
      troops: [{ name: 'Dragon', quantity: 10, level: null }],
      heroes: [{ name: 'Archer Queen', level: null, equipment: [] }],
      spells: [{ name: 'Rage', quantity: 3, level: null }],
      siege_machines: [{ name: 'Battle Blimp', quantity: 1, level: null }],
      clan_castle_troops: [],
      strategy_preference: 'air',
      notes: null,
      computed_troop_housing: 200,
      computed_spell_housing: 6,
      unknown_unit_warnings: [],
      created_at: '2026-12-04T12:00:00Z',
      updated_at: '2026-12-04T12:00:00Z',
    },
    strategies: [
      {
        id: 50,
        session_id: 10,
        war_id: SYNTHETIC_WAR.id,
        strategy_code: 'strat_alpha',
        name: 'Plan A — Low-Pressure Air Funnel',
        archetype: 'air',
        revision_number: 1,
        status: 'proposed',
        generation_mode: 'deterministic_baseline',
        provenance_tag: 'DERIVED_RESULT',
        recommended_army: {
          troops: [{ name: 'Dragon', quantity: 10, level: null }],
          heroes: [{ name: 'Archer Queen', level: null, equipment: [] }],
          spells: [{ name: 'Rage', quantity: 3, level: null }],
          siege: 'Battle Blimp',
        },
        entry_point: { x: 0.8, y: 0.76, compass: "South-East (4-5 o'clock)", label: 'SE Entry' },
        funnel_plan: {
          arrows: [{ from: { x: 0.7, y: 0.8 }, to: { x: 0.6, y: 0.6 }, label: 'Left Funnel' }],
          method: 'Trim flanks before main Dragon push.',
        },
        main_route: [
          { x: 0.8, y: 0.76, stage: 'Entry', note: 'Start push' },
          { x: 0.5, y: 0.5, stage: 'Core', note: 'Push Town Hall' },
        ],
        alternative_route: [
          { x: 0.2, y: 0.2, stage: 'Alt', note: 'Opposite flank' },
          { x: 0.5, y: 0.5, stage: 'Core', note: 'Converge' },
        ],
        hero_sequence: [
          { order: 1, hero_name: 'Archer Queen', level: null, role: 'Flank Funnel', timing_window: 'After flank trim' },
        ],
        siege_recommendation: 'Battle Blimp',
        spell_stages: [
          {
            stage_order: 1,
            spell_name: 'Rage',
            quantity: 3,
            timing_window: 'Main pack entering core cluster',
            target_x: 0.55,
            target_y: 0.55,
            reason: 'Accelerate DPS through Scattershot core.',
          },
        ],
        deployment_stages: [
          {
            stage_order: 1,
            name: 'Phase 1 — Funnel Creation',
            timing_window: 'Opening stage',
            units: ['Dragon'],
            action: 'Trim outer corners.',
          },
          {
            stage_order: 2,
            name: 'Phase 2 — Core Push',
            timing_window: 'After funnel confirmed',
            units: ['Dragon'],
            action: 'Send main Dragon line + Blimp.',
          },
        ],
        timing_windows: ['Opening stage', 'After funnel confirmed'],
        threats_addressed: ['[102] Scattershot'],
        known_weaknesses: ['Hidden traps unseen in static screenshot'],
        required_assumptions: ['Confirmed base layout matches active war'],
        supporting_evidence: ['1 confirmed building'],
        explanations: {
          why_entry_point: 'Lowest perimeter threat from SE.',
          why_army_composition: 'Uses supplied 10 Dragons.',
          greatest_threats: 'Scattershot splash.',
          funnel_execution: 'Trim flank edges.',
          fallback_if_path_fails: 'Pivot Archer Queen opposite.',
          missing_information: 'Clan Castle unknown.',
        },
        created_at: '2026-12-04T12:00:00Z',
      },
    ],
    red_team_findings: [
      {
        id: 200,
        session_id: 10,
        strategy_id: 50,
        war_id: SYNTHETIC_WAR.id,
        finding_code: 'rt_predicted_trap_corridor',
        category: 'trap_zone',
        severity: 'medium',
        trap_classification: 'PREDICTED_TRAP_ZONE',
        affected_route: 'core_corridor',
        affected_region: { x: 0.5, y: 0.5, radius: 0.08, label: 'Predicted Trap Zone' },
        evidence: ['Layout corridor midpoint'],
        risk_explanation: 'Likely Seeking Air Mine corridor before Town Hall.',
        confidence: 0.52,
        mitigation: 'Send 1 Coco Balloon ahead of Battle Blimp.',
        confirmed_status: 'hypothetical',
        rejects_strategy: false,
        provenance_tag: 'HYPOTHETICAL_SCENARIO',
        created_at: '2026-12-04T12:00:00Z',
      },
    ],
    critic_reviews: [
      {
        id: 300,
        session_id: 10,
        strategy_id: 50,
        war_id: SYNTHETIC_WAR.id,
        critique_summary: 'Critic Review [REVISE]: Validated army bounds; missing CC intel.',
        verified_strengths: ['Army respects player inventory'],
        weaknesses: ['Predicted trap zone unconfirmed'],
        unsupported_claims: [],
        contradictions: [],
        missing_evidence: [],
        required_corrections: ['Confirm CC and Town Hall position'],
        unresolved_uncertainty: ['Hidden traps remain unknown'],
        review_status: 'revise',
        generation_mode: 'deterministic_baseline',
        provenance_tag: 'DERIVED_RESULT',
        created_at: '2026-12-04T12:00:00Z',
      },
    ],
    validation_reports: [
      {
        id: 400,
        session_id: 10,
        strategy_id: 50,
        war_id: SYNTHETIC_WAR.id,
        status: 'NEEDS_MORE_INFORMATION',
        checks: [
          {
            check_name: 'troop_availability_and_capacity',
            passed: true,
            severity: 'info',
            message: '200/320 housing valid.',
          },
          {
            check_name: 'base_information_completeness',
            passed: false,
            severity: 'warning',
            message: 'Confirm at least 2 base buildings.',
          },
        ],
        blocking_errors: [],
        warnings: ['Clan Castle missing'],
        missing_requirements: ['Confirm at least 2 buildings'],
        validator_version: 'visual_validator_v1_deterministic',
        created_at: '2026-12-04T12:00:00Z',
      },
    ],
    counterfactuals: [],
    latest_blueprint: null,
    live_callouts: [],
    ...overrides,
  };
}

function setupModule2Fetch(stateRef: { detail: VisualSessionDetail }) {
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    const method = init?.method ?? 'GET';

    // Module 1 boot endpoints
    if (url.endsWith('/health')) return jsonRes(SYNTHETIC_HEALTH);
    if (url.endsWith('/wars')) return jsonRes([SYNTHETIC_WAR]);
    if (url.endsWith('/intelligence/modules')) return jsonRes(SYNTHETIC_MODULES);
    if (url.includes('/intelligence/report')) return jsonRes(SYNTHETIC_INTEL_REPORT);
    if (url.includes('/players')) return jsonRes(SYNTHETIC_PLAYERS);
    if (url.includes('/targets')) return jsonRes(SYNTHETIC_TARGETS);
    if (url.includes('/assessments')) return jsonRes(SYNTHETIC_ASSESSMENTS);
    if (url.includes('/optimizer/history')) return jsonRes([SYNTHETIC_HISTORY_ITEM]);
    if (url.includes('/optimizer/evaluation')) return jsonRes(SYNTHETIC_REAL_WAR_EVALUATION_TIED);

    // Module 2 endpoints
    if (url.endsWith('/visual-lab/capabilities')) return jsonRes(BASE_CAPABILITIES);
    if (url.includes('/visual-lab/sessions?') || url.endsWith('/visual-lab/sessions')) {
      if (method === 'POST') return jsonRes(stateRef.detail.session, 201);
      return jsonRes([stateRef.detail.session]);
    }
    if (url.endsWith('/visual-lab/sessions/10')) return jsonRes(stateRef.detail);
    if (url.endsWith('/images') && method === 'POST') {
      return jsonRes(stateRef.detail.active_media, 201);
    }
    if (url.endsWith('/analyze') && method === 'POST') {
      return jsonRes({
        session_id: 10,
        media_asset: stateRef.detail.active_media,
        capabilities: BASE_CAPABILITIES,
        detections: stateRef.detail.detections,
        disclosure: 'OpenCV ROI proposals only; confirm buildings manually.',
      });
    }
    if (url.endsWith('/detections') && method === 'POST') {
      const body = JSON.parse(String(init?.body ?? '{}'));
      const added = {
        ...stateRef.detail.detections[1],
        id: 199,
        building_class: body.building_class,
        label: body.label ?? 'Town Hall',
      };
      stateRef.detail = { ...stateRef.detail, detections: [...stateRef.detail.detections, added] };
      return jsonRes(added, 201);
    }
    if (url.endsWith('/confirm-detections') && method === 'POST') {
      return jsonRes(stateRef.detail.confirmed_layout);
    }
    if (url.includes('/threat-map')) return jsonRes(stateRef.detail.threat_map);
    if (url.endsWith('/army') && method === 'POST') return jsonRes(stateRef.detail.army_config);
    if (url.endsWith('/strategies/generate') && method === 'POST') {
      return jsonRes(stateRef.detail.strategies);
    }
    if (url.endsWith('/red-team') && method === 'POST') return jsonRes(stateRef.detail.red_team_findings);
    if (url.endsWith('/critic-review') && method === 'POST') return jsonRes(stateRef.detail.critic_reviews[0]);
    if (url.endsWith('/validate') && method === 'POST') return jsonRes(stateRef.detail.validation_reports[0]);
    if (url.endsWith('/counterfactuals') && method === 'POST') {
      const body = JSON.parse(String(init?.body ?? '{}'));
      const cf = {
        id: 777,
        session_id: 10,
        baseline_strategy_id: 50,
        war_id: SYNTHETIC_WAR.id,
        scenario_type: body.scenario_type,
        title: `Hypothetical: ${body.scenario_type}`,
        parameters: body,
        modified_strategy: {
          strategy_id: 50,
          name: 'Modified Counterfactual',
          entry_point: { x: 0.2, y: 0.22, compass: 'NW', label: 'NW Alt' },
          main_route: [],
          recommended_army: {},
          spell_stages: [],
        },
        changed_decisions: ['Entry shifted from SE to NW due to blocked primary sector.'],
        constraint_recheck: {
          housing_feasible: true,
          route_in_bounds: true,
          archetype_preserved: true,
          notes: [],
        },
        comparison_delta: {
          baseline_entry: { x: 0.8, y: 0.76, compass: 'SE' },
          modified_entry: { x: 0.2, y: 0.22, compass: 'NW' },
          entry_shifted: true,
          outcome_claim_disclosure: 'Hypothetical comparison only; no stars claimed.',
        },
        explanation: 'Primary entry sector shifted to NW.',
        provenance_tag: 'HYPOTHETICAL_SCENARIO' as const,
        created_at: '2026-12-04T12:05:00Z',
      };
      stateRef.detail = { ...stateRef.detail, counterfactuals: [cf] };
      return jsonRes(cf);
    }
    if (url.includes('/blueprint')) {
      const bp = {
        id: 888,
        session_id: 10,
        strategy_id: 50,
        war_id: SYNTHETIC_WAR.id,
        media_asset_id: 1,
        blueprint_version: 1,
        validation_status: 'NEEDS_MORE_INFORMATION' as const,
        layers: {
          coordinate_system: 'normalized_0_to_1',
          strategy_id: 50,
          strategy_name: 'Plan A',
          archetype: 'air',
          validation_status: 'NEEDS_MORE_INFORMATION' as const,
          buildings: [
            {
              detection_id: 102,
              building_class: 'scattershot',
              label: 'Scattershot',
              bbox: { x: 0.32, y: 0.35, w: 0.07, h: 0.07 },
              center: { x: 0.355, y: 0.385 },
              confidence: 1.0,
              detection_source: 'user_manual',
              verification_status: 'confirmed',
              is_manual_override: true,
              provenance_tag: 'VERIFIED_INPUT' as const,
              evidence: 'Confirmed by player',
            },
          ],
          threat_coverage: stateRef.detail.threat_map!.coverage_zones,
          overlapping_zones: [],
          cc_range: stateRef.detail.threat_map!.cc_range,
          trap_zones: [
            {
              finding_id: 200,
              finding_code: 'rt_predicted_trap_corridor',
              trap_classification: 'PREDICTED_TRAP_ZONE' as const,
              region: { x: 0.5, y: 0.5, radius: 0.08, label: 'Trap Pocket' },
              risk_explanation: 'Hypothetical trap zone',
              confidence: 0.52,
              confirmed_status: 'hypothetical',
              provenance_tag: 'HYPOTHETICAL_SCENARIO' as const,
              evidence: ['Corridor midpoint'],
            },
          ],
          risk_indicators: [],
          entry_marker: {
            x: 0.8,
            y: 0.76,
            compass: 'SE',
            label: 'SE Entry',
            provenance_tag: 'HYPOTHETICAL_SCENARIO' as const,
            evidence: 'Lowest pressure perimeter',
          },
          funnel_arrows: [
            {
              from: { x: 0.7, y: 0.8 },
              to: { x: 0.6, y: 0.6 },
              label: 'Trim',
              provenance_tag: 'HYPOTHETICAL_SCENARIO' as const,
              evidence: 'Funnel flank',
            },
          ],
          main_route: stateRef.detail.strategies[0].main_route.map((p) => ({
            ...p,
            provenance_tag: 'HYPOTHETICAL_SCENARIO' as const,
          })),
          alternative_routes: stateRef.detail.strategies[0].alternative_route.map((p) => ({
            ...p,
            provenance_tag: 'HYPOTHETICAL_SCENARIO' as const,
          })),
          spell_markers: stateRef.detail.strategies[0].spell_stages.map((s) => ({
            ...s,
            provenance_tag: 'HYPOTHETICAL_SCENARIO' as const,
          })),
          deployment_stages: stateRef.detail.strategies[0].deployment_stages,
          visual_legend: {
            VERIFIED_INPUT: 'User confirmed buildings',
            HYPOTHETICAL_SCENARIO: 'Attack plan routes',
          },
        },
        created_at: '2026-12-04T12:00:00Z',
      };
      stateRef.detail = { ...stateRef.detail, latest_blueprint: bp };
      return jsonRes(bp);
    }

    return jsonRes({ error: { message: `Unhandled URL ${url}` } }, 404);
  });

  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

describe('Module 2 — Visual Counterfactual Attack Lab UI', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('walks through Screen 1-8 end-to-end: upload, scout manual add, threat map, army, tactician, red team/critic, counterfactual, and blueprint', async () => {
    const user = userEvent.setup();
    const stateRef = { detail: makeSessionDetail() };
    setupModule2Fetch(stateRef);

    render(<App />);
    await waitFor(() => expect(screen.getByText(/Deterministic intelligence processing/i)).toBeInTheDocument());

    // Screen 1: Visual War Room + PNG screenshot upload
    await user.click(screen.getAllByText('Visual War Room')[0]);
    await waitFor(() => expect(screen.getByText(/HUMAN-ASSISTED CV PIPELINE/i)).toBeInTheDocument(), {
      timeout: 5000,
    });

    const fileInput = screen.getByLabelText('Upload Base Screenshot') as HTMLInputElement;
    const pngFile = new File([new Uint8Array([137, 80, 78, 71])], 'enemy_war_base.png', { type: 'image/png' });
    fireEvent.change(fileInput, { target: { files: [pngFile] } });
    await waitFor(() => expect(screen.getByText('Run Scout Analysis')).toBeInTheDocument());

    // Screen 2: Scout Intelligence + Manual Building Placement
    await user.click(screen.getAllByText('Scout Intelligence')[0]);
    await waitFor(() => expect(screen.getByLabelText('Scout Base Interactive Canvas')).toBeInTheDocument());
    await user.click(screen.getByText(/Add Scattershot at Center/i));

    // Screen 3: Threat Map (honest missing CC disclosure)
    await user.click(screen.getAllByText('Threat Map')[0]);
    await waitFor(() => expect(screen.getByText(/Clan Castle Status: MISSING CC/i)).toBeInTheDocument());

    // Screen 4: Army Configuration
    await user.click(screen.getAllByText('Army Configuration')[0]);
    await user.click(await screen.findByText('Save Army Configuration', {}, { timeout: 5000 }));
    await waitFor(() => expect(screen.getByText(/Army saved/i)).toBeInTheDocument());

    // Screen 5: Battle Tactician
    await user.click(screen.getAllByText('Battle Tactician')[0]);
    await waitFor(() => expect(screen.getByText('Plan A — Low-Pressure Air Funnel')).toBeInTheDocument());
    await user.click(screen.getByText('Generate Competing Strategies'));

    // Screen 6: Red Team & Critic & Validator
    await user.click(screen.getAllByText('Red Team & Critic')[0]);
    await waitFor(() => expect(screen.getByText('PREDICTED_TRAP_ZONE')).toBeInTheDocument());
    expect(screen.getByText('NEEDS_MORE_INFORMATION')).toBeInTheDocument();

    // Screen 7: Counterfactual Lab
    await user.click(screen.getAllByText('Counterfactual Lab')[0]);
    await user.click(await screen.findByText('Simulate Counterfactual Scenario', {}, { timeout: 5000 }));
    await waitFor(() => expect(screen.getByText(/Entry shifted from SE to NW/i)).toBeInTheDocument());

    // Screen 8: Interactive Attack Blueprint
    await user.click(screen.getAllByText('Attack Blueprint')[0]);
    await user.click(
      await screen.findByRole('button', { name: /Render \/ Refresh Blueprint/i }, { timeout: 5000 })
    );
    await waitFor(() => expect(screen.getByLabelText('Interactive Attack Blueprint Viewport')).toBeInTheDocument());
    expect(screen.getByText('Blueprint Layer Toggles')).toBeInTheDocument();
  }, 15000);

  it('handles browser screen-sharing denial AND clean WebSocket start/stop lifecycle on Screen 9', async () => {
    const user = userEvent.setup();
    const stateRef = { detail: makeSessionDetail() };
    setupModule2Fetch(stateRef);

    // 1. Denied getDisplayMedia permission test
    Object.defineProperty(navigator, 'mediaDevices', {
      configurable: true,
      value: {
        getDisplayMedia: vi.fn().mockRejectedValue(new Error('Permission denied by user')),
      },
    });

    render(<App />);
    await waitFor(() => expect(screen.getByText(/Deterministic intelligence processing/i)).toBeInTheDocument());
    await user.click(screen.getAllByText('Live Raid Assistant')[0]);
    await waitFor(() => expect(screen.getByText('Start Screen Sharing')).toBeInTheDocument());

    await user.click(screen.getByText('Start Screen Sharing'));
    await waitFor(() => expect(screen.getByText(/permission denied/i)).toBeInTheDocument());

    // 2. Granted getDisplayMedia + Mock WebSocket callout + Stop Sharing
    const stopTrackSpy = vi.fn();
    Object.defineProperty(navigator, 'mediaDevices', {
      configurable: true,
      value: {
        getDisplayMedia: vi.fn().mockResolvedValue({
          getVideoTracks: () => [{ stop: stopTrackSpy, onended: null }],
          getTracks: () => [{ stop: stopTrackSpy }],
        }),
      },
    });

    const sentMessages: unknown[] = [];
    class MockWebSocket {
      static OPEN = 1;
      readyState = 1;
      onopen: (() => void) | null = null;
      onmessage: ((e: { data: string }) => void) | null = null;
      onerror: (() => void) | null = null;
      onclose: (() => void) | null = null;
      constructor(_url: string) {
        setTimeout(() => {
          this.onopen?.();
          this.onmessage?.({
            data: JSON.stringify({
              type: 'callout',
              callout: {
                id: 901,
                session_id: 10,
                strategy_id: 50,
                war_id: SYNTHETIC_WAR.id,
                event_code: 'evt_test_1',
                callout_text: 'Advisory for Phase 1 — Funnel Creation: Trim corner flanks.',
                related_stage: 'Phase 1 — Funnel Creation',
                evidence_source: 'dHash transition + Plan A',
                confidence: 0.72,
                processing_mode: 'opencv_dhash_stage_advisor',
                is_uncertain: false,
                frame_metrics: { processing_ms: 4.2 },
                created_at: '2026-12-04T12:10:00Z',
              },
            }),
          });
        }, 0);
      }
      send(data: unknown) {
        sentMessages.push(data);
      }
      close() {
        this.readyState = 3;
      }
    }
    vi.stubGlobal('WebSocket', MockWebSocket);

    await user.click(screen.getByText('Start Screen Sharing'));
    await waitFor(() =>
      expect(screen.getAllByText(/Advisory for Phase 1 — Funnel Creation/i).length).toBeGreaterThanOrEqual(1)
    );

    await user.click(screen.getByText('Stop Screen Sharing'));
    expect(stopTrackSpy).toHaveBeenCalled();
    expect(sentMessages.some((m) => String(m).includes('stop'))).toBe(true);
  });

  it('surfaces backend error states cleanly on Visual War Room when API is offline', async () => {
    const user = userEvent.setup();
    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.endsWith('/health')) return jsonRes(SYNTHETIC_HEALTH);
        if (url.endsWith('/wars')) return jsonRes([SYNTHETIC_WAR]);
        if (url.endsWith('/intelligence/modules')) return jsonRes(SYNTHETIC_MODULES);
        if (url.includes('/intelligence/report')) return jsonRes(SYNTHETIC_INTEL_REPORT);
        if (url.includes('/players')) return jsonRes(SYNTHETIC_PLAYERS);
        if (url.includes('/targets')) return jsonRes(SYNTHETIC_TARGETS);
        if (url.includes('/assessments')) return jsonRes(SYNTHETIC_ASSESSMENTS);
        if (url.includes('/optimizer/history')) return jsonRes([SYNTHETIC_HISTORY_ITEM]);
        if (url.includes('/optimizer/evaluation')) return jsonRes(SYNTHETIC_REAL_WAR_EVALUATION_TIED);
        throw new Error('Backend Visual Lab connection refused');
      })
    );

    render(<App />);
    await waitFor(() => expect(screen.getByText(/Deterministic intelligence processing/i)).toBeInTheDocument());
    await user.click(screen.getAllByText('Visual War Room')[0]);
    await waitFor(() => expect(screen.getByText(/Backend Visual Lab connection refused/i)).toBeInTheDocument());
  });

  it('supports crop/rotate transform, Scout Intelligence Report, Chained Agent Pipeline ledger, and Blueprint Stage Stepper', async () => {
    const user = userEvent.setup();
    const baseDetail = makeSessionDetail({
      latest_scout_report: {
        id: 1,
        session_id: 10,
        war_id: SYNTHETIC_WAR.id,
        media_asset_id: 1,
        provider_used: 'gemini_vision:gemini-test',
        analysis_status: 'OK',
        created_at: '2026-12-04T12:01:00Z',
        report: {
          town_hall: { found: true, status: 'PROBABLE', confidence: 0.91, center_x: 0.5, center_y: 0.55, estimated_level: 15 },
          symmetry_and_layout: 'Symmetric core with offset Town Hall compartment',
          wall_and_compartments: 'Closed core rings surrounding Eagle and Inferno towers',
          possible_entry_directions: ['South-East (4-5 o\'clock)'],
          funnel_opportunities: ['Trim corner storages with Baby Dragon'],
          limitations: ['Hidden traps remain unobservable in static screenshots.'],
        },
      },
      latest_orchestration: {
        id: 7,
        session_id: 10,
        war_id: SYNTHETIC_WAR.id,
        status: 'COMPLETED',
        max_revisions: 2,
        revisions_performed: 1,
        final_strategy_id: 50,
        final_validation_status: 'VALID_WITH_WARNINGS',
        error_summary: null,
        created_at: '2026-12-04T12:02:00Z',
        steps: [
          { agent_name: 'Scout Agent', stage: 'SCOUT', status: 'COMPLETED', summary: 'Found 6 defenses', decisions: [], errors: [] },
          { agent_name: 'Critic Agent', stage: 'CRITIC', status: 'COMPLETED', summary: 'Requested entry refinement', decisions: [], errors: [] },
        ],
      },
      latest_blueprint: {
        id: 888,
        session_id: 10,
        strategy_id: 50,
        war_id: SYNTHETIC_WAR.id,
        media_asset_id: 1,
        blueprint_version: 1,
        validation_status: 'VALID_WITH_WARNINGS',
        created_at: '2026-12-04T12:03:00Z',
        layers: {
          coordinate_system: 'normalized_0_to_1',
          strategy_id: 50,
          strategy_name: 'Plan A',
          archetype: 'air',
          validation_status: 'VALID_WITH_WARNINGS',
          buildings: [],
          threat_coverage: [],
          overlapping_zones: [],
          cc_range: { available: false, status: 'missing_cc', center_x: null, center_y: null, trigger_range_tiles: null, normalized_radius: null, provenance_tag: 'MISSING_INFORMATION', note: 'Missing CC' },
          trap_zones: [],
          risk_indicators: [],
          entry_marker: { x: 0.8, y: 0.76, compass: 'SE', label: 'SE Entry', provenance_tag: 'HYPOTHETICAL_SCENARIO', evidence: 'Test' },
          funnel_arrows: [],
          main_route: [
            { x: 0.8, y: 0.76, stage: 'Entry', note: 'Start', provenance_tag: 'HYPOTHETICAL_SCENARIO' },
            { x: 0.5, y: 0.5, stage: 'Core', note: 'Finish', provenance_tag: 'HYPOTHETICAL_SCENARIO' },
          ],
          alternative_routes: [],
          spell_markers: [],
          hero_markers: [{ hero_name: 'Archer Queen', order: 1, role: 'Flank Funnel', timing_window: 'Opening', x: 0.72, y: 0.78, provenance_tag: 'HYPOTHETICAL_SCENARIO' }],
          siege_path: [{ x: 0.8, y: 0.76, label: 'Launch Battle Blimp' }, { x: 0.5, y: 0.5, label: 'Town Hall Core' }],
          deployment_stages: [{ stage_order: 1, name: 'Phase 1 — Funnel Creation', timing_window: 'Opening', units: ['Dragon'], action: 'Trim outer corners first.' }],
          visual_legend: { VERIFIED_INPUT: 'Confirmed user annotations' },
        },
      },
    });
    const fetchCalls: string[] = [];

    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        const method = (init?.method ?? 'GET').toUpperCase();
        fetchCalls.push(`${method} ${url}`);
        if (url.endsWith('/health')) return jsonRes(SYNTHETIC_HEALTH);
        if (url.endsWith('/wars')) return jsonRes([SYNTHETIC_WAR]);
        if (url.endsWith('/intelligence/modules')) {
          return jsonRes([
            SYNTHETIC_MODULES[0],
            { module_id: 'module_2', name: 'Visual Attack Lab', implemented: true, status_note: 'Active' },
            SYNTHETIC_MODULES[2],
          ]);
        }
        if (url.includes('/intelligence/report')) return jsonRes(SYNTHETIC_INTEL_REPORT);
        if (url.includes('/players')) return jsonRes(SYNTHETIC_PLAYERS);
        if (url.includes('/targets')) return jsonRes(SYNTHETIC_TARGETS);
        if (url.includes('/assessments')) return jsonRes(SYNTHETIC_ASSESSMENTS);
        if (url.includes('/optimizer/history')) return jsonRes([SYNTHETIC_HISTORY_ITEM]);
        if (url.includes('/optimizer/evaluation')) return jsonRes(SYNTHETIC_REAL_WAR_EVALUATION_TIED);
        if (url.includes('/visual-lab/capabilities')) return jsonRes(BASE_CAPABILITIES);
        if (url.endsWith(`/visual-lab/sessions?war_id=${SYNTHETIC_WAR.id}`) && method === 'GET') {
          return jsonRes([baseDetail.session]);
        }
        if (url.endsWith('/visual-lab/sessions/10') && method === 'GET') return jsonRes(baseDetail);
        if (url.includes('/images/1/transform') && method === 'POST') return jsonRes(baseDetail.active_media);
        if (url.endsWith('/visual-lab/sessions/10/orchestrate') && method === 'POST') {
          return jsonRes(baseDetail.latest_orchestration);
        }
        if (url.includes('/blueprint') && method === 'GET') return jsonRes(baseDetail.latest_blueprint);
        return jsonRes({});
      })
    );

    render(<App />);
    await waitFor(() => expect(screen.getByText(/Deterministic intelligence processing/i)).toBeInTheDocument());

    await user.click(screen.getAllByText('Visual War Room')[0]);
    await waitFor(() => expect(screen.getByText('Rotate 90°')).toBeInTheDocument());
    await user.click(screen.getByText('Rotate 90°'));
    await waitFor(() => expect(fetchCalls.some((c) => c.includes('/images/1/transform'))).toBe(true));

    await user.click(screen.getByText('Run Chained Agent Pipeline'));
    await waitFor(() => expect(fetchCalls.some((c) => c.includes('/orchestrate'))).toBe(true));

    await user.click(screen.getAllByText('Scout Intelligence')[0]);
    await waitFor(() => expect(screen.getByText('Scout Intelligence Report')).toBeInTheDocument());
    expect(screen.getByText(/Symmetric core with offset Town Hall compartment/i)).toBeInTheDocument();

    await user.click(screen.getAllByText('Red Team & Critic')[0]);
    await waitFor(() =>
      expect(screen.getByText(/Chained Multi-Agent Orchestration Ledger/i)).toBeInTheDocument()
    );

    await user.click(screen.getAllByText('Attack Blueprint')[0]);
    await waitFor(() => expect(screen.getByText(/Deployment Stage Stepper/i)).toBeInTheDocument());
  });

  it('resets army draft across session switches, edits full detection attributes safely, flags blueprint strategy mismatch, and cleans up unexpected WS close', async () => {
    const user = userEvent.setup();
    const detailSession10 = makeSessionDetail();
    const detailSession11 = makeSessionDetail({
      session: {
        ...detailSession10.session,
        id: 11,
        title: 'Fresh Empty Session #11',
        status: 'created',
      },
      army_config: null,
      strategies: [
        detailSession10.strategies[0],
        {
          ...detailSession10.strategies[0],
          id: 51,
          strategy_code: 'strat_beta',
          name: 'Plan B — Direct Dive',
          entry_point: { x: 0.2, y: 0.22, compass: 'NW', label: 'NW Entry' },
        },
      ],
      latest_blueprint: {
        id: 888,
        session_id: 10,
        strategy_id: 50,
        war_id: SYNTHETIC_WAR.id,
        media_asset_id: 1,
        blueprint_version: 1,
        validation_status: 'VALID',
        created_at: '2026-12-04T12:00:00Z',
        layers: {
          coordinate_system: 'normalized_0_to_1',
          strategy_id: 50,
          strategy_name: 'Plan A',
          archetype: 'air',
          validation_status: 'VALID',
          buildings: [],
          threat_coverage: [],
          overlapping_zones: [],
          cc_range: { available: false, status: 'missing_cc', center_x: null, center_y: null, trigger_range_tiles: null, normalized_radius: null, provenance_tag: 'MISSING_INFORMATION', note: 'Missing' },
          trap_zones: [],
          risk_indicators: [],
          entry_marker: { x: 0.8, y: 0.76, compass: 'SE', label: 'SE Entry', provenance_tag: 'HYPOTHETICAL_SCENARIO', evidence: 'Test' },
          funnel_arrows: [],
          main_route: [
            { x: 0.8, y: 0.76, stage: 'Entry', note: 'Start', provenance_tag: 'HYPOTHETICAL_SCENARIO' },
            { x: 0.5, y: 0.5, stage: 'Core', note: 'End', provenance_tag: 'HYPOTHETICAL_SCENARIO' },
          ],
          alternative_routes: [],
          spell_markers: [],
          hero_markers: [],
          siege_path: [],
          deployment_stages: [],
          visual_legend: { VERIFIED_INPUT: 'Confirmed' },
        },
      },
    });
    const patchedBodies: Array<Record<string, unknown>> = [];

    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        const method = (init?.method ?? 'GET').toUpperCase();
        if (url.endsWith('/health')) return jsonRes(SYNTHETIC_HEALTH);
        if (url.endsWith('/wars')) return jsonRes([SYNTHETIC_WAR]);
        if (url.endsWith('/intelligence/modules')) return jsonRes(SYNTHETIC_MODULES);
        if (url.includes('/intelligence/report')) return jsonRes(SYNTHETIC_INTEL_REPORT);
        if (url.includes('/players')) return jsonRes(SYNTHETIC_PLAYERS);
        if (url.includes('/targets')) return jsonRes(SYNTHETIC_TARGETS);
        if (url.includes('/assessments')) return jsonRes(SYNTHETIC_ASSESSMENTS);
        if (url.includes('/optimizer/history')) return jsonRes([SYNTHETIC_HISTORY_ITEM]);
        if (url.includes('/optimizer/evaluation')) return jsonRes(SYNTHETIC_REAL_WAR_EVALUATION_TIED);
        if (url.endsWith('/visual-lab/capabilities')) return jsonRes(BASE_CAPABILITIES);
        if (url.includes('/visual-lab/sessions?') || url.endsWith('/visual-lab/sessions')) {
          return jsonRes([detailSession10.session, detailSession11.session]);
        }
        if (url.endsWith('/visual-lab/sessions/10')) return jsonRes(detailSession10);
        if (url.endsWith('/visual-lab/sessions/11')) return jsonRes(detailSession11);
        if (url.includes('/detections/') && method === 'PATCH') {
          const body = JSON.parse(String(init?.body ?? '{}')) as Record<string, unknown>;
          patchedBodies.push(body);
          return jsonRes({
            ...detailSession10.detections[0],
            ...body,
            verification_status: 'confirmed',
          });
        }
        return jsonRes({});
      })
    );

    render(<App />);
    await waitFor(() => expect(screen.getByText(/Deterministic intelligence processing/i)).toBeInTheDocument());

    // 1. Scout Intelligence: inspect detection, edit class + label + estimated_level
    await user.click(screen.getAllByText('Scout Intelligence')[0]);
    await waitFor(() => expect(screen.getAllByText(/Unclassified Salient ROI/i).length).toBeGreaterThanOrEqual(1));
    await user.click(screen.getAllByText(/Unclassified Salient ROI/i)[0]);
    await user.selectOptions(screen.getByLabelText('Edit Building Class'), 'scattershot');
    const labelInput = screen.getByLabelText('Edit Building Label');
    await user.clear(labelInput);
    await user.type(labelInput, 'North Scatter');
    const levelInput = screen.getByLabelText('Edit Estimated Level');
    await user.type(levelInput, '4');
    await user.click(screen.getByText('Save & Confirm'));
    await waitFor(() =>
      expect(
        patchedBodies.some(
          (b) => b.building_class === 'scattershot' && b.label === 'North Scatter' && b.estimated_level === 4
        )
      ).toBe(true)
    );

    // 2. Switch to Session #11 (which has army_config=null) -> verify Army Configuration resets instead of leaking Session #10
    await user.click(screen.getAllByText('Army Configuration')[0]);
    await waitFor(() => expect(screen.getByText(/Saved Troop Space: 200\/320/i)).toBeInTheDocument());
    const sessionSelect = screen.getByLabelText('Active Visual Lab Session');
    await user.selectOptions(sessionSelect, '11');
    await waitFor(() => expect(screen.queryByText(/Saved Troop Space:/i)).not.toBeInTheDocument());
    expect(screen.getByText(/Live Troop Draft: 270\/320/i)).toBeInTheDocument();

    // 3. Switch to Plan B on Battle Tactician then inspect Blueprint strategy mismatch banner
    await user.click(screen.getAllByText('Battle Tactician')[0]);
    await waitFor(() => expect(screen.getByText('Plan B — Direct Dive')).toBeInTheDocument());
    await user.click(screen.getByText('Plan B — Direct Dive'));
    await user.click(screen.getAllByText('Attack Blueprint')[0]);
    await waitFor(() =>
      expect(screen.getByText(/Displayed blueprint belongs to Strategy #50, while Strategy #51 is selected/i)).toBeInTheDocument()
    );

    // 4. Verify unexpected WebSocket close stops screen-sharing stream cleanly (no stale closure bug)
    const stopTrackSpy = vi.fn();
    Object.defineProperty(navigator, 'mediaDevices', {
      configurable: true,
      value: {
        getDisplayMedia: vi.fn().mockResolvedValue({
          getVideoTracks: () => [{ stop: stopTrackSpy, onended: null }],
          getTracks: () => [{ stop: stopTrackSpy }],
        }),
      },
    });
    const wsHolder: { current: { onopen: (() => void) | null; onclose: (() => void) | null } | null } = {
      current: null,
    };
    class DropTestWebSocket {
      static OPEN = 1;
      readyState = 1;
      onopen: (() => void) | null = null;
      onmessage: ((e: { data: string }) => void) | null = null;
      onerror: (() => void) | null = null;
      onclose: (() => void) | null = null;
      constructor(_url: string) {
        wsHolder.current = this;
        setTimeout(() => {
          this.onopen?.();
        }, 0);
      }
      send() {}
      close() {
        this.readyState = 3;
      }
    }
    vi.stubGlobal('WebSocket', DropTestWebSocket);
    await user.click(screen.getAllByText('Live Raid Assistant')[0]);
    await waitFor(() => expect(screen.getByText('Start Screen Sharing')).toBeInTheDocument());
    await user.click(screen.getByText('Start Screen Sharing'));
    await waitFor(() => expect(screen.getByText('Stop Screen Sharing')).toBeInTheDocument());
    wsHolder.current?.onclose?.();
    await waitFor(() => expect(screen.getByText(/closed unexpectedly/i)).toBeInTheDocument());
    expect(stopTrackSpy).toHaveBeenCalled();
  });
});
