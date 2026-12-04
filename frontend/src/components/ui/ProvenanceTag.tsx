import type { ProvenanceKind } from '../../types/warRoom';
import { StatusBadge } from './StatusBadge';

const LABELS: Record<ProvenanceKind, { text: string; tone: 'green' | 'blue' | 'amber' | 'red' }> = {
  verified_input: { text: 'Verified Input', tone: 'green' },
  derived_calculation: { text: 'Derived Calculation', tone: 'blue' },
  missing_information: { text: 'Missing Information', tone: 'amber' },
  unverified_assumption: { text: 'Unverified Assumption', tone: 'amber' },
};

export function ProvenanceTag({ kind }: { kind: ProvenanceKind }) {
  const cfg = LABELS[kind];
  return <StatusBadge tone={cfg.tone}>{cfg.text}</StatusBadge>;
}
