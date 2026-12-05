import { render, screen, waitFor } from '@testing-library/react';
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

function jsonRes(data: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    text: async () => JSON.stringify(data),
    json: async () => data,
  } as unknown as Response;
}

describe('Module 1 War Attack Predictor UI', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('navigates to War Attack Predictor, shows Mode 2 NOT_IMPLEMENTED and runs Mode 1 prediction', async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = typeof input === 'string' ? input : input.toString();
      const method = (init?.method ?? 'GET').toUpperCase();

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

      if (url.endsWith('/api/v1/war-predictor/status')) {
        return jsonRes({
          coc_api_configured: true,
          coc_api_base_url: 'https://api.clashofclans.com/v1',
          dataset_rows: 48,
          distinct_wars: 4,
          three_star_rate: 0.625,
          min_rows_required: 30,
          min_wars_required: 3,
          mode_1_ready: true,
          mode_2_status: 'NOT_IMPLEMENTED',
          mode_2_note: 'Mode 2 is NOT IMPLEMENTED.',
          latest_model: {
            id: 1,
            model_version: 'pre_attack_rf_test_v1',
            mode: 'pre_attack',
            status: 'READY',
            algorithm: 'CalibratedRandomForestClassifier(sigmoid_cv3)',
            dataset_rows: 48,
            distinct_wars: 4,
            positive_rate: 0.625,
            feature_names: ['th_diff', 'attacker_th', 'defender_th'],
            forbidden_post_attack_features: ['stars', 'destruction_pct', 'duration_seconds', 'is_three_star'],
            metrics: { cv_accuracy: 0.72, cv_roc_auc: 0.78, cv_brier_score: 0.19, confusion_matrix: [[10, 8], [5, 25]] },
            feature_importances: [{ feature: 'th_diff', importance: 0.42 }],
            notes: null,
            trained_at: '2026-12-05T00:00:00Z',
          },
          recent_snapshots_count: 1,
        });
      }

      if (url.endsWith('/api/v1/war-predictor/predict') && method === 'POST') {
        const body = JSON.parse(String(init?.body ?? '{}'));
        if (body.mode === 'in_attack_live') {
          return jsonRes({
            mode: 'in_attack_live',
            status: 'NOT_IMPLEMENTED',
            provenance_tag: 'MISSING_INFORMATION',
            three_star_probability: null,
            three_star_probability_pct: null,
            uncertainty_band: 'NOT_IMPLEMENTED',
            confidence_note: 'Mode 2 (In-Attack Live Predictor) is NOT IMPLEMENTED.',
            model_version: null,
            dataset_rows: 0,
            distinct_wars: 0,
            attacker_historical_stats: null,
            feature_values_used: {},
            top_feature_importances: [],
            forbidden_post_attack_excluded: ['stars', 'destruction_pct', 'duration_seconds'],
            limitations: [],
          });
        }
        return jsonRes({
          mode: 'pre_attack',
          status: 'PREDICTED',
          provenance_tag: 'DERIVED_RESULT',
          three_star_probability: 0.76,
          three_star_probability_pct: 76.0,
          uncertainty_band: 'HIGH_THREE_STAR_LIKELIHOOD',
          confidence_note: 'Calibrated from 48 pre-attack records across 4 wars.',
          model_version: 'pre_attack_rf_test_v1',
          dataset_rows: 48,
          distinct_wars: 4,
          attacker_historical_stats: null,
          feature_values_used: { th_diff: 1 },
          top_feature_importances: [{ feature: 'th_diff', importance: 0.42 }],
          forbidden_post_attack_excluded: ['stars', 'destruction_pct', 'duration_seconds'],
          limitations: [],
        });
      }

      return jsonRes({});
    });

    vi.stubGlobal('fetch', fetchMock);
    const user = userEvent.setup();
    render(<App />);

    const navBtn = await screen.findByRole('button', { name: /War Attack Predictor/i });
    await user.click(navBtn);

    expect(await screen.findByText(/MODE 1 READY \(48 attacks \/ 4 wars\)/i, {}, { timeout: 5000 })).toBeInTheDocument();
    expect(screen.getAllByText(/NOT_IMPLEMENTED/i).length).toBeGreaterThan(0);

    await user.click(screen.getByRole('button', { name: /Predict Pre-Attack 3-Star Odds/i }));
    await waitFor(() => {
      expect(screen.getByText(/76% 3-Star Likelihood/i)).toBeInTheDocument();
    });

    await user.click(screen.getByRole('button', { name: /Check Mode 2 Live Predictor/i }));
    await waitFor(() => {
      expect(screen.getByText(/Mode 2 Status: NOT_IMPLEMENTED/i)).toBeInTheDocument();
    });
  });
});
