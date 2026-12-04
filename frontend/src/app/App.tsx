import { Loader2 } from 'lucide-react';
import { CommandShell } from '../components/layout/CommandShell';
import { AgentCouncilView } from '../modules/agents/AgentCouncilView';
import { ArmyConfigurationView } from '../modules/attack-lab/ArmyConfigurationView';
import { AttackBlueprintView } from '../modules/attack-lab/AttackBlueprintView';
import { BattleTacticianView } from '../modules/attack-lab/BattleTacticianView';
import { CounterfactualLabView } from '../modules/attack-lab/CounterfactualLabView';
import { LiveRaidAssistantView } from '../modules/attack-lab/LiveRaidAssistantView';
import { RedTeamCriticView } from '../modules/attack-lab/RedTeamCriticView';
import { ScoutIntelligenceView } from '../modules/attack-lab/ScoutIntelligenceView';
import { ThreatMapView } from '../modules/attack-lab/ThreatMapView';
import { VisualLabProvider } from '../modules/attack-lab/VisualLabContext';
import { VisualWarRoomView } from '../modules/attack-lab/VisualWarRoomView';
import { HistoryReportsView } from '../modules/citadel/HistoryReportsView';
import { SettingsView } from '../modules/citadel/SettingsView';
import { Module3Provider } from '../modules/village-progression/Module3Context';
import { VillageProgressionView } from '../modules/village-progression/VillageProgressionView';
import { CompatibilityAssessmentView } from '../modules/war-intelligence/CompatibilityAssessmentView';
import { EnemyTargetManagementView } from '../modules/war-intelligence/EnemyTargetManagementView';
import { EvaluationDashboardView } from '../modules/war-intelligence/EvaluationDashboardView';
import { OptimizationResultsView } from '../modules/war-intelligence/OptimizationResultsView';
import { PlayerManagementView } from '../modules/war-intelligence/PlayerManagementView';
import { WarAllocationOptimizerView } from '../modules/war-intelligence/WarAllocationOptimizerView';
import { WarAttackPredictorView } from '../modules/war-intelligence/WarAttackPredictorView';
import { WarCommandCenterView } from '../modules/war-intelligence/WarCommandCenterView';
import { useWarRoom, WarRoomProvider } from './WarRoomContext';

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
            <WarRoomWorkspace />
          </CommandShell>
        </Module3Provider>
      </VisualLabProvider>
    </WarRoomProvider>
  );
}

export default App;
