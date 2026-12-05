import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { App } from '../app/App';
import {
  SYNTHETIC_ASSESSMENTS,
  SYNTHETIC_BENCHMARK_RESULT,
  SYNTHETIC_HEALTH,
  SYNTHETIC_HISTORY_ITEM,
  SYNTHETIC_INTEL_REPORT,
  SYNTHETIC_MODULES,
  SYNTHETIC_OPTIMIZER_RUN,
  SYNTHETIC_PLAYERS,
  SYNTHETIC_REAL_WAR_EVALUATION_TIED,
  SYNTHETIC_TARGETS,
  SYNTHETIC_WAR,
} from './fixtures';
import { countUnassignedAvailableTargets } from '../types/warRoom';

function createFetchResponse(data: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => data,
  } as unknown as Response;
}

function setupHappyPathFetch(overrides?: {
  onOptimize?: () => Promise<Response> | Response;
  onCreatePlayer?: (body: unknown) => Promise<Response> | Response;
}) {
  const players = [...SYNTHETIC_PLAYERS];
  const history = [SYNTHETIC_HISTORY_ITEM];

  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    const method = init?.method ?? 'GET';

    if (url.endsWith('/health')) return createFetchResponse(SYNTHETIC_HEALTH);
    if (url.endsWith('/wars')) return createFetchResponse([SYNTHETIC_WAR]);
    if (url.endsWith('/intelligence/modules')) return createFetchResponse(SYNTHETIC_MODULES);
    if (url.includes('/intelligence/report')) return createFetchResponse(SYNTHETIC_INTEL_REPORT);

    if (url.includes('/players') && method === 'GET') return createFetchResponse(players);
    if (url.endsWith('/players') && method === 'POST') {
      const parsed = JSON.parse(String(init?.body ?? '{}'));
      if (overrides?.onCreatePlayer) return overrides.onCreatePlayer(parsed);
      const created = {
        ...SYNTHETIC_PLAYERS[0],
        id: 99,
        name: parsed.name,
        town_hall: parsed.town_hall,
        remaining_attacks: parsed.remaining_attacks,
      };
      players.push(created);
      return createFetchResponse(created, 201);
    }

    if (url.includes('/targets') && method === 'GET') return createFetchResponse(SYNTHETIC_TARGETS);
    if (url.includes('/assessments') && method === 'GET') return createFetchResponse(SYNTHETIC_ASSESSMENTS);
    if (url.includes('/optimizer/history')) return createFetchResponse(history);
    if (url.includes('/optimizer/evaluation')) return createFetchResponse(SYNTHETIC_REAL_WAR_EVALUATION_TIED);
    if (url.includes('/optimizer/benchmark/synthetic')) return createFetchResponse(SYNTHETIC_BENCHMARK_RESULT);
    if (url.endsWith('/optimizer/run') && method === 'POST') {
      if (overrides?.onOptimize) return overrides.onOptimize();
      return createFetchResponse(SYNTHETIC_OPTIMIZER_RUN);
    }

    return createFetchResponse({ error: { message: `Unhandled mock route: ${method} ${url}` } }, 404);
  });

  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

describe('ClashMind AI War Command Center', () => {
  it('renders loading state then displays dashboard KPIs and deterministic disclosure', async () => {
    let resolveHealth!: (res: Response) => void;
    const pendingHealth = new Promise<Response>((resolve) => {
      resolveHealth = resolve;
    });

    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.endsWith('/health')) return pendingHealth;
        if (url.endsWith('/wars')) return createFetchResponse([SYNTHETIC_WAR]);
        if (url.endsWith('/intelligence/modules')) return createFetchResponse(SYNTHETIC_MODULES);
        if (url.includes('/intelligence/report')) return createFetchResponse(SYNTHETIC_INTEL_REPORT);
        if (url.includes('/players')) return createFetchResponse(SYNTHETIC_PLAYERS);
        if (url.includes('/targets')) return createFetchResponse(SYNTHETIC_TARGETS);
        if (url.includes('/assessments')) return createFetchResponse(SYNTHETIC_ASSESSMENTS);
        if (url.includes('/optimizer/history')) return createFetchResponse([SYNTHETIC_HISTORY_ITEM]);
        if (url.includes('/optimizer/evaluation')) return createFetchResponse(SYNTHETIC_REAL_WAR_EVALUATION_TIED);
        if (url.includes('/optimizer/benchmark/synthetic')) return createFetchResponse(SYNTHETIC_BENCHMARK_RESULT);
        return createFetchResponse({});
      })
    );

    render(<App />);
    expect(screen.getByText(/Connecting to ClashMind AI backend/i)).toBeInTheDocument();

    resolveHealth(createFetchResponse(SYNTHETIC_HEALTH));

    await waitFor(() => {
      expect(screen.getByText(/SYNTH_Allied vs SYNTH_Opponent/i)).toBeInTheDocument();
    });

    expect(screen.getByText(/Deterministic intelligence processing service/i)).toBeInTheDocument();
    expect(screen.getByText(/75%/i)).toBeInTheDocument();
    expect(screen.getAllByText(/SYNTHETIC TEST FIXTURE/i).length).toBeGreaterThanOrEqual(1);
  });

  it('displays API error state cleanly when backend fails without misleading green intel banner', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async () =>
        createFetchResponse(
          { error: { code: 'SERVICE_UNAVAILABLE', message: 'SQLite backend unreachable' } },
          503
        )
      )
    );

    render(<App />);

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent(/SQLite backend unreachable/i);
    });
    expect(
      screen.getByText(/Intelligence report unavailable — connect and sync with backend/i)
    ).toBeInTheDocument();
    expect(
      screen.queryByText(/All active player-target pairs have verified assessments/i)
    ).not.toBeInTheDocument();
  });

  it('validates player input client-side and integrates valid player creation with API', async () => {
    const user = userEvent.setup();
    const fetchMock = setupHappyPathFetch();
    render(<App />);

    await waitFor(() => {
      expect(screen.getByText(/SYNTH_Allied vs SYNTH_Opponent/i)).toBeInTheDocument();
    });

    await user.click(screen.getByRole('button', { name: /Player Management/i }));

    // Submit empty name -> triggers client-side validation error without calling POST
    await user.click(await screen.findByRole('button', { name: /Add Player to Roster/i }, { timeout: 5000 }));
    expect(screen.getByRole('alert')).toHaveTextContent(/Player name is required/i);

    // Valid player submission
    await user.type(screen.getByLabelText(/Player Name/i), 'SYNTH_Charlie');
    await user.click(screen.getByRole('button', { name: /Add Player to Roster/i }));

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/v1/players',
        expect.objectContaining({
          method: 'POST',
          body: expect.stringContaining('SYNTH_Charlie'),
        })
      );
    });

    await waitFor(() => {
      expect(screen.getByText('SYNTH_Charlie')).toBeInTheDocument();
    });
  });

  it('leaves missing assessment cells blank (no fabricated default) and validates score bounds', async () => {
    const user = userEvent.setup();
    setupHappyPathFetch();
    render(<App />);

    await waitFor(() => {
      expect(screen.getByText(/SYNTH_Allied vs SYNTH_Opponent/i)).toBeInTheDocument();
    });

    await user.click(screen.getByRole('button', { name: /Compatibility Matrix/i }));

    // Select the unassessed MISSING cell (SYNTH_Bravo x #2 SYNTH_Base2)
    await user.click(await screen.findByRole('button', { name: /MISSING/i }, { timeout: 5000 }));
    const scoreInput = screen.getByLabelText(/Utility Score/i) as HTMLInputElement;
    expect(scoreInput.value).toBe('');

    // Submitting blank score must fail validation instead of coercing '' to 0
    await user.click(screen.getByRole('button', { name: /Save Assessment/i }));
    expect(screen.getByRole('alert')).toHaveTextContent(
      /Utility score must be a finite number between 0 and 100/i
    );

    // Out-of-bounds score must also fail validation
    await user.type(scoreInput, '150');
    await user.click(screen.getByRole('button', { name: /Save Assessment/i }));

    expect(screen.getByRole('alert')).toHaveTextContent(
      /Utility score must be a finite number between 0 and 100/i
    );
  });

  it('navigates cleanly across all seven screens including Enemy Targets empty/populated states', async () => {
    const user = userEvent.setup();
    setupHappyPathFetch();
    render(<App />);

    await waitFor(() => {
      expect(screen.getByText(/SYNTH_Allied vs SYNTH_Opponent/i)).toBeInTheDocument();
    });

    const nav = screen.getByRole('navigation', { name: /War Command Navigation/i });
    const navLabels = [
      /War Command Center/i,
      /Player Management/i,
      /Enemy Targets/i,
      /Compatibility Matrix/i,
      /War Optimizer/i,
      /Explainable Results/i,
      /Evaluation Dashboard/i,
    ];

    for (const label of navLabels) {
      await user.click(within(nav).getByRole('button', { name: label }));
    }
    expect(await screen.findByText(/Persisted Real War Optimization History/i, {}, { timeout: 5000 })).toBeInTheDocument();
  });

  it('runs OR-Tools optimizer with loading state, renders results, explainability, and evaluation dashboard', async () => {
    const user = userEvent.setup();
    let resolveOpt!: (res: Response) => void;
    const pendingOpt = new Promise<Response>((resolve) => {
      resolveOpt = resolve;
    });

    setupHappyPathFetch({
      onOptimize: () => pendingOpt,
    });

    render(<App />);
    await waitFor(() => {
      expect(screen.getByText(/SYNTH_Allied vs SYNTH_Opponent/i)).toBeInTheDocument();
    });

    const nav = screen.getByRole('navigation', { name: /War Command Navigation/i });
    await user.click(within(nav).getByRole('button', { name: /War Optimizer/i }));
    await user.click(screen.getByRole('button', { name: /Optimize War Allocation/i }));

    expect(screen.getByRole('button', { name: /Solving CP-SAT/i })).toBeDisabled();

    resolveOpt(createFetchResponse(SYNTHETIC_OPTIMIZER_RUN));

    await waitFor(() => {
      expect(screen.getByText('165.00')).toBeInTheDocument();
    });

    expect(screen.getByText('90.00')).toBeInTheDocument();
    expect(screen.getByText('+75.00')).toBeInTheDocument();
    expect(screen.getByText(/OR-Tools outperformed greedy/i)).toBeInTheDocument();

    // Navigate to Explainable Results and check disclaimer & reasoning
    await user.click(screen.getByRole('button', { name: /Inspect Explainability/i }));
    expect(screen.getByText(/Explainable War Allocation/i)).toBeInTheDocument();
    expect(screen.getByText(/NOT an attack success probability/i)).toBeInTheDocument();
    expect(screen.getByText(/Why Selected by OR-Tools/i)).toBeInTheDocument();

    // Navigate to Evaluation Dashboard and check Real War Evaluation vs Synthetic Benchmark separation
    await user.click(within(nav).getByRole('button', { name: /Evaluation Dashboard/i }));
    const historyHeading = screen.getByText(/Persisted Real War Optimization History/i);
    const historySection = historyHeading.closest('div');
    expect(historySection).not.toBeNull();
    expect(within(historySection!).getByText('#42')).toBeInTheDocument();

    expect(screen.getByText(/A\. Real War Evaluation/i)).toBeInTheDocument();
    expect(
      screen.getByText(
        /Both algorithms found the same total utility for this dataset\. This result does not establish an optimization advantage for either algorithm\./i
      )
    ).toBeInTheDocument();

    await waitFor(() => {
      expect(screen.getByText(/185 vs 110/i)).toBeInTheDocument();
    });
    expect(screen.getByText(/SYNTHETIC ADVERSARIAL BENCHMARK/i)).toBeInTheDocument();
    expect(
      screen.getByText(
        /OR-Tools found a higher-utility feasible global allocation than the greedy baseline on this benchmark\./i
      )
    ).toBeInTheDocument();
  });

  it('uses shared unassigned_available_targets predicate excluding closed and zero-capacity targets', () => {
    const count = countUnassignedAvailableTargets([
      {
        enemy_target_id: 1,
        map_position: 1,
        target_name: 'Available_Unassigned',
        town_hall: 16,
        is_available: true,
        attack_capacity: 1,
        assigned_attacks: 0,
        uncovered_slots: 1,
        reason: 'Open',
      },
      {
        enemy_target_id: 2,
        map_position: 2,
        target_name: 'Closed_Target',
        town_hall: 14,
        is_available: false,
        attack_capacity: 1,
        assigned_attacks: 0,
        uncovered_slots: 0,
        reason: 'Closed',
      },
      {
        enemy_target_id: 3,
        map_position: 3,
        target_name: 'Zero_Cap',
        town_hall: 15,
        is_available: true,
        attack_capacity: 0,
        assigned_attacks: 0,
        uncovered_slots: 0,
        reason: 'Zero cap',
      },
      {
        enemy_target_id: 4,
        map_position: 4,
        target_name: 'Partial_Cleanup',
        town_hall: 15,
        is_available: true,
        attack_capacity: 2,
        assigned_attacks: 1,
        uncovered_slots: 1,
        reason: 'Partial',
      },
    ]);
    expect(count).toBe(1);
  });
});
