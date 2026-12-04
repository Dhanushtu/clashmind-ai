import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { App } from '../app/App';
import { AGENT_ROSTER } from '../modules/agents/agentRoster';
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

describe('ClashMind AI Game-Style UI Transformation & Agent System', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    localStorage.clear();

    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = typeof input === 'string' ? input : input.toString();

      if (url.endsWith('/health')) return jsonRes(SYNTHETIC_HEALTH);
      if (url.includes('/intelligence/modules')) {
        return jsonRes([
          SYNTHETIC_MODULES[0],
          { ...SYNTHETIC_MODULES[1], implemented: true, status_note: 'Active Visual Attack Lab' },
          SYNTHETIC_MODULES[2], // module_3 implemented: false
        ]);
      }
      if (url.includes('/wars')) return jsonRes([SYNTHETIC_WAR]);
      if (url.includes('/players')) return jsonRes(SYNTHETIC_PLAYERS);
      if (url.includes('/targets')) return jsonRes(SYNTHETIC_TARGETS);
      if (url.includes('/assessments')) return jsonRes(SYNTHETIC_ASSESSMENTS);
      if (url.includes('/intelligence/report')) return jsonRes(SYNTHETIC_INTEL_REPORT);
      if (url.includes('/optimizer/history')) return jsonRes([SYNTHETIC_HISTORY_ITEM]);
      if (url.includes('/optimizer/evaluation')) return jsonRes(SYNTHETIC_REAL_WAR_EVALUATION_TIED);
      if (url.includes('/visual-lab/capabilities')) {
        return jsonRes({
          detector_mode: 'human_assisted_cv_pipeline',
          automatic_model_available: false,
          model_name: 'None',
          model_source: 'OpenCV',
          model_license: 'Apache-2.0',
          supported_classes: ['town_hall', 'scattershot'],
          limitations: [],
        });
      }
      if (url.includes('/visual-lab/sessions')) return jsonRes([]);
      return jsonRes({});
    });
  });

  it('renders all 9 distinct agent portraits cleanly, enforces honest backend states, and opens interactive agent dossiers', async () => {
    const user = userEvent.setup();
    render(<App />);

    await waitFor(() =>
      expect(screen.getByText(/Deterministic intelligence processing/i)).toBeInTheDocument()
    );

    // Header emblem renders with dedicated game artwork
    const emblem = document.querySelector('img[src="/assets/clashmind-emblem.png"]');
    expect(emblem).not.toBeNull();

    // Every agent portrait in AGENT_ROSTER is unique and rendered in the Game Lobby Council
    expect(AGENT_ROSTER).toHaveLength(9);
    const uniquePortraitPaths = new Set(AGENT_ROSTER.map((a) => a.portraitPath));
    expect(uniquePortraitPaths.size).toBe(9);

    for (const agent of AGENT_ROSTER) {
      expect(screen.getAllByText(agent.name).length).toBeGreaterThanOrEqual(1);
      const portraitImg = document.querySelector(`img[src="${agent.portraitPath}"]`);
      expect(portraitImg).not.toBeNull();
    }

    // Honest Module 3 disclosure: UNAVAILABLE badge is rendered for unimplemented Module 3 agents
    expect(screen.getAllByText('UNAVAILABLE').length).toBeGreaterThanOrEqual(2);
    expect(screen.getAllByText('COMPLETED').length).toBeGreaterThanOrEqual(2);

    // Clicking an agent opens the interactive GameModal Profile Dossier
    const intelButtons = screen.getAllByRole('button', { name: /Royal Strategist & Commander/i });
    await user.click(intelButtons[0]);

    const dialog = await screen.findByRole('dialog');
    expect(within(dialog).getByText(/Intelligence Agent — Character Dossier/i)).toBeInTheDocument();
    expect(within(dialog).getByText(/Royal Strategist & Commander/i)).toBeInTheDocument();
    expect(
      within(dialog).getByText(/Analyze verified War, Player, and Enemy Target states/i)
    ).toBeInTheDocument();

    // Close modal via Close button
    await user.click(within(dialog).getByRole('button', { name: /Close Intelligence Agent/i }));
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
  });

  it('navigates across Citadel Council, Chronicles, Settings, and Module 3 Empty Village Workspace honestly without fake progression data', async () => {
    const user = userEvent.setup();
    render(<App />);

    await waitFor(() =>
      expect(screen.getByText(/Deterministic intelligence processing/i)).toBeInTheDocument()
    );

    const nav = screen.getByRole('navigation', { name: 'War Command Navigation' });

    // Navigate to AI Agent Council
    await user.click(within(nav).getByRole('button', { name: /AI Agent Council/i }));
    await waitFor(() =>
      expect(screen.getByText(/Grand AI Agent Council/i)).toBeInTheDocument()
    );

    // Navigate to History / Reports
    await user.click(within(nav).getByRole('button', { name: /History \/ Reports/i }));
    await waitFor(() => expect(screen.getByText(/Export JSON Chronicle/i)).toBeInTheDocument());
    expect(screen.getByText(/#42/)).toBeInTheDocument();

    // Navigate to Settings
    await user.click(within(nav).getByRole('button', { name: /^Settings/i }));
    await waitFor(() =>
      expect(screen.getByText(/Citadel Settings & Runtime Diagnostics/i)).toBeInTheDocument()
    );
    expect(screen.getByText('sqlite')).toBeInTheDocument();

    // Navigate to Module 3 Village Progression (must start empty with honest UNAVAILABLE warning)
    await user.click(within(nav).getByRole('button', { name: /Village Progression/i }));
    await waitFor(() =>
      expect(screen.getByText(/Honest Backend Boundary Disclosure/i)).toBeInTheDocument()
    );
    expect(screen.getByText(/Empty Village Setup/i)).toBeInTheDocument();

    // Enter real user-supplied village info (saved locally in browser)
    await user.type(screen.getByPlaceholderText('e.g. 16'), '16');
    await user.type(screen.getByPlaceholderText('e.g. 6'), '6');
    await user.type(screen.getByPlaceholderText('e.g. 14.5M'), '14.5M');
    await user.click(screen.getByRole('button', { name: /Save Village Profile/i }));

    await waitFor(() => expect(screen.getByText('TH16')).toBeInTheDocument());
    expect(screen.getByText('14.5M')).toBeInTheDocument();
  });
});
