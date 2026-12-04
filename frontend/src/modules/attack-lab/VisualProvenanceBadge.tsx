import { StatusBadge } from '../../components/ui/StatusBadge';
import type { VisualProvenanceTag } from '../../types/warRoom';

const PROVENANCE_CONFIG: Record<
  VisualProvenanceTag,
  { text: string; tone: 'green' | 'blue' | 'amber' | 'red' | 'slate' }
> = {
  VERIFIED_INPUT: { text: 'Verified Input', tone: 'green' },
  DERIVED_RESULT: { text: 'Derived Calculation', tone: 'blue' },
  HYPOTHETICAL_SCENARIO: { text: 'Hypothetical Plan', tone: 'amber' },
  MISSING_INFORMATION: { text: 'Missing Information', tone: 'red' },
  LLM_GENERATED_CLAIM: { text: 'Gemini Claim', tone: 'slate' },
};

export function VisualProvenanceBadge({ tag }: { tag: VisualProvenanceTag }) {
  const cfg = PROVENANCE_CONFIG[tag] ?? { text: tag, tone: 'slate' as const };
  return <StatusBadge tone={cfg.tone}>{cfg.text}</StatusBadge>;
}
