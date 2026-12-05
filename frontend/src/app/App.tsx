import { Loader2 } from 'lucide-react';
import { lazy, Suspense } from 'react';
import { CommandShell } from '../components/layout/CommandShell';
import { VisualLabProvider } from '../modules/attack-lab/VisualLabContext';
import { Module3Provider } from '../modules/village-progression/Module3Context';
import { WarCommandCenterView } from '../modules/war-intelligence/WarCommandCenterView';
import { useWarRoom, WarRoomProvider } from './WarRoomContext';

const AgentCouncilView = lazy(() =>
  import('../modules/agents/AgentCouncilView').then((m) => ({ default: m.AgentCouncilView }))
);
const ArmyConfigurationView = lazy(() =>
  import('../modules/attack-lab/ArmyConfigurationView').then((m) => ({ default: m.ArmyConfigurationView }))
);
const AttackBlueprintView = lazy(() =>
  import('../modules/attack-lab/AttackBlueprintView').then((m) => ({ default: m.AttackBlueprintView }))
);
const BattleTacticianView = lazy(() =>
  import('../modules/attack-lab/BattleTacticianView').then((m) => ({ default: m.BattleTacticianView }))
);
const CounterfactualLabView = lazy(() =>
  import('../modules/attack-lab/CounterfactualLabView').then((m) => ({ default: m.CounterfactualLabView }))
);
const LiveRaidAssistantView = lazy(() =>
  import('../modules/attack-lab/LiveRaidAssistantView').then((m) => ({ default: m.LiveRaidAssistantView }))
);
const RedTeamCriticView = lazy(() =>
  import('../modules/attack-lab/RedTeamCriticView').then((m) => ({ default: m.RedTeamCriticView }))
);
const ScoutIntelligenceView = lazy(() =>
  import('../modules/attack-lab/ScoutIntelligenceView').then((m) => ({ default: m.ScoutIntelligenceView }))
);
const ThreatMapView = lazy(() =>
  import('../modules/attack-lab/ThreatMapView').then((m) => ({ default: m.ThreatMapView }))
);
const VisualWarRoomView = lazy(() =>
  import('../modules/attack-lab/VisualWarRoomView').then((m) => ({ default: m.VisualWarRoomView }))
);
const HistoryReportsView = lazy(() =>
  import('../modules/citadel/HistoryReportsView').then((m) => ({ default: m.HistoryReportsView }))
);
const SettingsView = lazy(() =>
  import('../modules/citadel/SettingsView').then((m) => ({ default: m.SettingsView }))
);
const VillageProgressionView = lazy(() =>
  import('../modules/village-progression/VillageProgressionView').then((m) => ({
    default: m.VillageProgressionView,
  }))
);
const CompatibilityAssessmentView = lazy(() =>
  import('../modules/war-intelligence/CompatibilityAssessmentView').then((m) => ({
    default: m.CompatibilityAssessmentView,
  }))
);
const EnemyTargetManagementView = lazy(() =>
  import('../modules/war-intelligence/EnemyTargetManagementView').then((m) => ({
    default: m.EnemyTargetManagementView,
  }))
);
const EvaluationDashboardView = lazy(() =>
  import('../modules/war-intelligence/EvaluationDashboardView').then((m) => ({
    default: m.EvaluationDashboardView,
  }))
);
const OptimizationResultsView = lazy(() =>
  import('../modules/war-intelligence/OptimizationResultsView').then((m) => ({
    default: m.OptimizationResultsView,
  }))
);
const PlayerManagementView = lazy(() =>
  import('../modules/war-intelligence/PlayerManagementView').then((m) => ({
    default: m.PlayerManagementView,
  }))
);
const WarAllocationOptimizerView = lazy(() =>
  import('../modules/war-intelligence/WarAllocationOptimizerView').then((m) => ({
    default: m.WarAllocationOptimizerView,
  }))
);
const WarAttackPredictorView = lazy(() =>
  import('../modules/war-intelligence/WarAttackPredictorView').then((m) => ({
    default: m.WarAttackPredictorView,
  }))
);

function ScreenLoadingFallback() {
  return (
    <div
      role="status"
      aria-live="polite"
      className="game-panel-forest flex min-h-[240px] items-center justify-center rounded-2xl"
    >
      <div className="flex items-center gap-3 font-mono text-xs text-amber-200">
        <Loader2 className="h-5 w-5 animate-spin text-amber-300" aria-hidden="true" />
        Loading command view...
      </div>
    </div>
  );
}

function WarRoomWorkspace() {
  const { activeScreen, isLoading, health } = useWarRoom();

  if (isLoading && !health) {
    return (
      <div className="game-panel-forest flex min-h-[320px] items-center justify-center rounded-2xl">
        <div className="flex items-center gap-3 font-mono text-xs text-amber-200">
          <Loader2 className="h-5 w-5 animate-spin text-amber-300" />
          Connecting to ClashMind AI backend...
        </div>
      </div>
    );
  }

  switch (activeScreen) {
    case 'command-center':
      return <WarCommandCenterView />;
    case 'agent-council':
      return <AgentCouncilView />;
    case 'history-reports':
      return <HistoryReportsView />;
    case 'settings':
      return <SettingsView />;
    case 'village-progression':
      return <VillageProgressionView />;
    case 'players':
      return <PlayerManagementView />;
    case 'targets':
      return <EnemyTargetManagementView />;
    case 'assessments':
      return <CompatibilityAssessmentView />;
    case 'optimizer':
      return <WarAllocationOptimizerView />;
    case 'results':
      return <OptimizationResultsView />;
    case 'evaluation':
      return <EvaluationDashboardView />;
    case 'war-predictor':
      return <WarAttackPredictorView />;
    case 'visual-war-room':
      return <VisualWarRoomView />;
    case 'scout-intelligence':
      return <ScoutIntelligenceView />;
    case 'threat-map':
      return <ThreatMapView />;
    case 'army-config':
      return <ArmyConfigurationView />;
    case 'battle-tactician':
      return <BattleTacticianView />;
    case 'red-team-critic':
      return <RedTeamCriticView />;
    case 'counterfactual-lab':
      return <CounterfactualLabView />;
    case 'attack-blueprint':
      return <AttackBlueprintView />;
    case 'live-assistant':
      return <LiveRaidAssistantView />;
  }
}

export function App() {
  return (
    <WarRoomProvider>
      <VisualLabProvider>
        <Module3Provider>
          <CommandShell>
            <Suspense fallback={<ScreenLoadingFallback />}>
              <WarRoomWorkspace />
            </Suspense>
          </CommandShell>
        </Module3Provider>
      </VisualLabProvider>
    </WarRoomProvider>
  );
}

export default App;
