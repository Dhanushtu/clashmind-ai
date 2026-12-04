import { ArrowRight, CheckCircle2, Info, ShieldAlert } from 'lucide-react';
import { ProvenanceTag } from '../../components/ui/ProvenanceTag';
import { StatusBadge } from '../../components/ui/StatusBadge';
import type { AssignedAttack } from '../../types/warRoom';

interface ExplainabilityPanelProps {
  assignment: AssignedAttack | null;
}

export function ExplainabilityPanel({ assignment }: ExplainabilityPanelProps) {
  if (!assignment) {
    return (
      <div className="game-panel-stone flex h-full min-h-[280px] items-center justify-center p-6 text-center text-xs text-slate-300">
        Select an assigned attack from the table to inspect OR-Tools explainability, alternative
        options, capacity constraints, and data provenance.
      </div>
    );
  }

  const { explanation } = assignment;

  return (
    <div className="game-panel-stone space-y-4 p-5">
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-800 pb-3">
        <div>
          <div className="font-mono text-[10px] tracking-widest text-sky-400 uppercase">
            Explainable War Allocation
          </div>
          <h3 className="mt-1 flex flex-wrap items-center gap-2 text-base font-semibold text-slate-100">
            <span>
              {assignment.player_name} <span className="font-mono text-xs text-sky-300">TH{assignment.player_town_hall}</span>
            </span>
            <ArrowRight className="h-4 w-4 text-slate-500" />
            <span>
              #{assignment.target_position} {assignment.target_name}{' '}
              <span className="font-mono text-xs text-sky-300">TH{assignment.target_town_hall}</span>
            </span>
          </h3>
        </div>
        <div className="text-right">
          <div className="font-mono text-[10px] text-slate-400 uppercase">Verified Utility</div>
          <div className="font-mono text-xl font-bold text-emerald-300">
            {assignment.utility_score.toFixed(2)}
          </div>
        </div>
      </div>

      {/* Explicit non-probability warning */}
      <div className="flex items-start gap-2 rounded border border-amber-500/30 bg-amber-500/10 px-3 py-2 text-[11px] text-amber-200">
        <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-400" />
        <span>{explanation.utility_disclaimer}</span>
      </div>

      {/* Why Eligible & Why Selected */}
      <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
        <div className="rounded-md border border-slate-800 bg-[#070c17] p-3">
          <div className="mb-1 flex items-center gap-1.5 font-mono text-[11px] text-emerald-300 uppercase">
            <CheckCircle2 className="h-3.5 w-3.5" />
            Why Eligible
          </div>
          <p className="text-xs leading-relaxed text-slate-300">{explanation.why_eligible}</p>
        </div>
        <div className="rounded-md border border-slate-800 bg-[#070c17] p-3">
          <div className="mb-1 flex items-center gap-1.5 font-mono text-[11px] text-sky-300 uppercase">
            <Info className="h-3.5 w-3.5" />
            Why Selected by OR-Tools
          </div>
          <p className="text-xs leading-relaxed text-slate-300">{explanation.why_selected}</p>
        </div>
      </div>

      {/* Capacity Constraints Applied */}
      <div className="rounded-md border border-slate-800 bg-[#070c17] p-3">
        <div className="mb-2 font-mono text-[11px] text-slate-400 uppercase">
          Applied Mathematical Constraints
        </div>
        <ul className="space-y-1 font-mono text-[11px] text-slate-300">
          {explanation.applied_constraints.map((c, idx) => (
            <li key={idx}>• {c}</li>
          ))}
        </ul>
      </div>

      {/* Alternative Assignments */}
      <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
        <div className="rounded-md border border-slate-800 bg-[#070c17] p-3">
          <div className="mb-2 font-mono text-[11px] text-slate-400 uppercase">
            Alternative Targets for {assignment.player_name}
          </div>
          {explanation.alternative_targets_for_player.length > 0 ? (
            <ul className="space-y-2 text-xs">
              {explanation.alternative_targets_for_player.map((alt) => (
                <li key={alt.entity_id} className="rounded border border-slate-800/70 p-2">
                  <div className="flex items-center justify-between font-medium text-slate-200">
                    <span>{alt.entity_name}</span>
                    <span className="font-mono text-sky-300">{alt.utility_score.toFixed(1)}</span>
                  </div>
                  <div className="mt-0.5 text-[11px] text-slate-400">{alt.outcome_note}</div>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-xs text-slate-500">No other eligible targets assessed for this player.</p>
          )}
        </div>

        <div className="rounded-lg border-2 border-[#3a424d] bg-[#161b22]/90 p-3">
          <div className="mb-2 font-mono text-[11px] text-amber-300/80 uppercase">
            Alternative Players for #{assignment.target_position}
          </div>
          {explanation.alternative_players_for_target.length > 0 ? (
            <ul className="space-y-2 text-xs">
              {explanation.alternative_players_for_target.map((alt) => (
                <li key={alt.entity_id} className="rounded border border-slate-800/70 p-2">
                  <div className="flex items-center justify-between font-medium text-slate-200">
                    <span>{alt.entity_name}</span>
                    <span className="font-mono text-sky-300">{alt.utility_score.toFixed(1)}</span>
                  </div>
                  <div className="mt-0.5 text-[11px] text-slate-400">{alt.outcome_note}</div>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-xs text-slate-500">No other eligible players assessed for this target.</p>
          )}
        </div>
      </div>

      {/* 4-Tier Provenance Distinction */}
      <div className="space-y-2.5 border-t border-[#3a424d] pt-3">
        <div className="font-game-display text-xs font-bold tracking-wider text-amber-200 uppercase">
          Epistemic Provenance Breakdown
        </div>
        <div className="grid grid-cols-1 gap-2.5 md:grid-cols-2">
          <div className="rounded-lg border border-emerald-500/35 bg-emerald-950/30 p-2.5 text-[11px]">
            <div className="mb-1.5">
              <ProvenanceTag kind="verified_input" />
            </div>
            <ul className="space-y-1 text-slate-300">
              {explanation.verified_inputs.map((v, i) => (
                <li key={i}>• {v}</li>
              ))}
            </ul>
          </div>

          <div className="rounded-lg border border-sky-500/35 bg-sky-950/30 p-2.5 text-[11px]">
            <div className="mb-1.5">
              <ProvenanceTag kind="derived_calculation" />
            </div>
            <ul className="space-y-1 text-slate-300">
              {explanation.derived_calculations.map((v, i) => (
                <li key={i}>• {v}</li>
              ))}
            </ul>
          </div>

          <div className="rounded-lg border border-amber-500/35 bg-amber-950/30 p-2.5 text-[11px]">
            <div className="mb-1.5">
              <ProvenanceTag kind="missing_information" />
            </div>
            {explanation.missing_information.length > 0 ? (
              <ul className="space-y-1 text-amber-200">
                {explanation.missing_information.map((v, i) => (
                  <li key={i}>• {v}</li>
                ))}
              </ul>
            ) : (
              <p className="text-slate-500">None flagged for this pair.</p>
            )}
          </div>

          <div className="rounded-lg border border-amber-500/35 bg-amber-950/30 p-2.5 text-[11px]">
            <div className="mb-1.5 flex items-center justify-between">
              <ProvenanceTag kind="unverified_assumption" />
              <ShieldAlert className="h-3.5 w-3.5 text-amber-400" />
            </div>
            {explanation.unverified_assumptions.length > 0 ? (
              <ul className="space-y-1 text-amber-200">
                {explanation.unverified_assumptions.map((v, i) => (
                  <li key={i}>• {v}</li>
                ))}
              </ul>
            ) : (
              <StatusBadge tone="green">No unverified assumptions flagged</StatusBadge>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
