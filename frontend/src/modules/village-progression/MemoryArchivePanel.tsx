import { AlertTriangle, BookOpen, CheckCircle2, Edit3, RefreshCw, ShieldAlert, Trash2 } from 'lucide-react';
import { useState, type FormEvent } from 'react';
import { GameButton, GoldButton } from '../../components/game/GameButton';
import { GamePanel, ParchmentPanel, StonePanel } from '../../components/game/GamePanels';
import { GameNotification } from '../../components/game/GameWidgets';
import { StatusBadge } from '../../components/ui/StatusBadge';
import type {
  MemoryCategory,
  MemoryPatternSummary,
  MemoryRecord,
  MemoryVerificationStatus,
} from '../../types/warRoom';
import { useModule3 } from './Module3Context';

const ALL_CATEGORIES: MemoryCategory[] = [
  'WAR_HISTORY',
  'ATTACK_STRATEGIES',
  'ARMY_CONFIGURATIONS',
  'BASE_ANALYSIS',
  'USER_CONFIRMED_OUTCOMES',
  'VILLAGE_PROGRESSION',
  'UPGRADE_HISTORY',
  'USER_PREFERENCES',
  'AGENT_DECISIONS',
];

function verificationTone(status: MemoryVerificationStatus): 'green' | 'blue' | 'amber' | 'slate' {
  switch (status) {
    case 'USER_CONFIRMED_FACT':
    case 'OBSERVED_OUTCOME':
      return 'green';
    case 'AI_RECOMMENDATION':
      return 'blue';
    case 'UNVERIFIED_INFO':
      return 'amber';
    default:
      return 'slate';
  }
}

export function MemoryArchivePanel({
  records,
  patterns,
}: {
  records: MemoryRecord[];
  patterns: MemoryPatternSummary;
}) {
  const { createMemory, updateMemory, deleteMemory, syncMemories, isMutating } = useModule3();

  const [categoryFilter, setCategoryFilter] = useState<string>('ALL');
  const [newCat, setNewCat] = useState<MemoryCategory>('USER_CONFIRMED_OUTCOMES');
  const [newTitle, setNewTitle] = useState('');
  const [newStatus, setNewStatus] = useState<MemoryVerificationStatus>('OBSERVED_OUTCOME');
  const [newStars, setNewStars] = useState('3');
  const [newNote, setNewNote] = useState('');
  const [editingId, setEditingId] = useState<number | null>(null);
  const [editTitle, setEditTitle] = useState('');
  const [editCorrectionNote, setEditCorrectionNote] = useState('');
  const [editStatus, setEditStatus] = useState<MemoryVerificationStatus>('USER_CONFIRMED_FACT');
  const [memErr, setMemErr] = useState<string | null>(null);

  const visibleRecords =
    categoryFilter === 'ALL'
      ? records
      : records.filter((r) => r.category === categoryFilter);

  async function handleCreate(e: FormEvent) {
    e.preventDefault();
    setMemErr(null);
    if (!newTitle.trim()) {
      setMemErr('Memory title is required.');
      return;
    }
    const effectiveStatus =
      newCat === 'USER_CONFIRMED_OUTCOMES' &&
      newStatus !== 'USER_CONFIRMED_FACT' &&
      newStatus !== 'OBSERVED_OUTCOME'
        ? 'OBSERVED_OUTCOME'
        : newStatus;

    const content: Record<string, unknown> = {
      note: newNote.trim() || newTitle.trim(),
    };
    if (newCat === 'USER_CONFIRMED_OUTCOMES') {
      content.stars = Number(newStars) || 0;
    }

    try {
      await createMemory({
        category: newCat,
        title: newTitle.trim(),
        verification_status: effectiveStatus,
        content,
      });
      setNewTitle('');
      setNewNote('');
    } catch (err) {
      setMemErr(err instanceof Error ? err.message : 'Unable to save memory record.');
    }
  }

  function startEditing(rec: MemoryRecord) {
    setEditingId(rec.id);
    setEditTitle(rec.title);
    setEditStatus(rec.verification_status);
    setEditCorrectionNote(rec.correction_note ?? '');
    setMemErr(null);
  }

  async function handleSaveEdit(e: FormEvent, id: number) {
    e.preventDefault();
    setMemErr(null);
    try {
      await updateMemory(id, {
        title: editTitle.trim(),
        verification_status: editStatus,
        correction_note: editCorrectionNote.trim() || 'Corrected by user Chief.',
      });
      setEditingId(null);
    } catch (err) {
      setMemErr(err instanceof Error ? err.message : 'Unable to update memory.');
    }
  }

  return (
    <div className="space-y-6">
      <GameNotification
        tone="info"
        title="Memory Hygiene & Fact-vs-Proposal Separation"
        message="Memory Agent indexes Module 1, 2, and 3 history across 9 categories. Proposed AI strategies always remain tagged AI_RECOMMENDATION (never outcomes). API keys, tokens, and passwords are blocked automatically."
      />

      {/* Pattern Summary */}
      <StonePanel
        title="Cross-Session Memory Pattern Summary"
        subtitle="Distilled strictly from persisted SQLite memory entries and user profile."
        headerRight={
          <GoldButton
            size="sm"
            loading={isMutating}
            icon={<RefreshCw className="h-3.5 w-3.5" />}
            onClick={() => void syncMemories()}
          >
            Sync Modules 1, 2 &amp; 3
          </GoldButton>
        }
      >
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div className="rounded-xl border border-amber-500/30 bg-black/35 p-3 text-xs">
            <div className="font-mono text-[10px] text-amber-300 uppercase">Total Memories</div>
            <div className="mt-1 font-mono text-lg font-bold text-amber-100">{patterns.total_records}</div>
          </div>
          <div className="rounded-xl border border-emerald-500/30 bg-black/35 p-3 text-xs">
            <div className="font-mono text-[10px] text-emerald-300 uppercase">Verified Outcomes</div>
            <div className="mt-1 font-mono text-lg font-bold text-emerald-100">{patterns.verified_outcome_count}</div>
          </div>
          <div className="rounded-xl border border-sky-500/30 bg-black/35 p-3 text-xs">
            <div className="font-mono text-[10px] text-sky-300 uppercase">AI Proposals Tagged</div>
            <div className="mt-1 font-mono text-lg font-bold text-sky-100">{patterns.ai_proposal_only_count}</div>
          </div>
          <div className="rounded-xl border border-purple-500/30 bg-black/35 p-3 text-xs">
            <div className="font-mono text-[10px] text-purple-300 uppercase">Completed Upgrades</div>
            <div className="mt-1 font-mono text-lg font-bold text-purple-100">{patterns.completed_upgrades_count}</div>
          </div>
        </div>
        <div className="mt-3 flex flex-wrap gap-2 text-xs text-slate-200">
          {patterns.inferred_preferred_armies.length > 0 && (
            <span className="rounded-lg border border-emerald-500/30 bg-emerald-950/35 px-2.5 py-1">
              Preferred Armies: {patterns.inferred_preferred_armies.join(', ')}
            </span>
          )}
          {patterns.notes.map((n, i) => (
            <span key={i} className="rounded-lg border border-slate-600/50 bg-black/35 px-2.5 py-1 text-[11px] text-slate-300">
              {n}
            </span>
          ))}
        </div>
      </StonePanel>

      {/* Log Verified Outcome / Preference / Memory */}
      <GamePanel
        title="Record Confirmed Outcome or Strategic Memory"
        subtitle="Record battle results, upgrade lessons, or Clan preferences (credentials/secrets rejected)."
      >
        <form onSubmit={(e) => void handleCreate(e)} className="space-y-3">
          <div className="grid gap-3 sm:grid-cols-3">
            <div>
              <label htmlFor="mem-cat-select" className="mb-1 block font-mono text-[11px] text-amber-200">Category</label>
              <select
                id="mem-cat-select"
                value={newCat}
                onChange={(e) => setNewCat(e.target.value as MemoryCategory)}
                className="w-full rounded-lg border border-amber-500/35 bg-[#121a14] px-3 py-2 text-xs text-amber-50"
              >
                {ALL_CATEGORIES.map((cat) => (
                  <option key={cat} value={cat}>
                    {cat}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="mem-status-select" className="mb-1 block font-mono text-[11px] text-amber-200">Verification Tag</label>
              <select
                id="mem-status-select"
                value={newStatus}
                onChange={(e) => setNewStatus(e.target.value as MemoryVerificationStatus)}
                className="w-full rounded-lg border border-amber-500/35 bg-[#121a14] px-3 py-2 text-xs text-amber-50"
              >
                <option value="OBSERVED_OUTCOME">OBSERVED_OUTCOME</option>
                <option value="USER_CONFIRMED_FACT">USER_CONFIRMED_FACT</option>
                <option value="AI_RECOMMENDATION">AI_RECOMMENDATION</option>
                <option value="UNVERIFIED_INFO">UNVERIFIED_INFO</option>
              </select>
            </div>
            {newCat === 'USER_CONFIRMED_OUTCOMES' && (
              <div>
                <label htmlFor="mem-stars-input" className="mb-1 block font-mono text-[11px] text-amber-200">Observed War Stars</label>
                <input
                  id="mem-stars-input"
                  type="number"
                  min={0}
                  max={3}
                  value={newStars}
                  onChange={(e) => setNewStars(e.target.value)}
                  className="w-full rounded-lg border border-amber-500/35 bg-black/45 px-3 py-2 font-mono text-xs text-amber-50"
                />
              </div>
            )}
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            <input
              type="text"
              required
              value={newTitle}
              onChange={(e) => setNewTitle(e.target.value)}
              placeholder="Title (e.g. CWL Day 2 Queen Charge LaLo 3-Star vs #3)"
              className="rounded-lg border border-amber-500/35 bg-black/45 px-3 py-2 text-xs text-amber-50"
            />
            <input
              type="text"
              value={newNote}
              onChange={(e) => setNewNote(e.target.value)}
              placeholder="Structured observation / outcome details"
              className="rounded-lg border border-amber-500/35 bg-black/45 px-3 py-2 text-xs text-amber-50"
            />
          </div>
          {memErr && (
            <div className="flex items-center gap-2 rounded border border-rose-500/40 bg-rose-950/50 px-3 py-2 text-xs text-rose-200">
              <ShieldAlert className="h-4 w-4 shrink-0" />
              <span>{memErr}</span>
            </div>
          )}
          <GameButton type="submit" size="sm" tone="emerald" loading={isMutating} icon={<CheckCircle2 className="h-3.5 w-3.5" />}>
            Save Memory Record
          </GameButton>
        </form>
      </GamePanel>

      {/* Filter Pills + Memory List */}
      <ParchmentPanel
        title={`Memory Ledger (${visibleRecords.length}/${records.length})`}
        badge={<BookOpen className="h-4 w-4 text-[#6d4b23]" />}
      >
        <div className="mb-4 flex flex-wrap gap-1.5">
          <button
            type="button"
            onClick={() => setCategoryFilter('ALL')}
            className={`rounded-md border px-2 py-1 font-mono text-[10px] font-bold uppercase ${
              categoryFilter === 'ALL'
                ? 'border-[#5a3b18] bg-[#4a2f12] text-amber-100'
                : 'border-[#a97f3c]/50 bg-white/50 text-[#4a2f12]'
            }`}
          >
            ALL ({records.length})
          </button>
          {ALL_CATEGORIES.map((cat) => (
            <button
              key={cat}
              type="button"
              onClick={() => setCategoryFilter(cat)}
              className={`rounded-md border px-2 py-1 font-mono text-[10px] font-bold uppercase ${
                categoryFilter === cat
                  ? 'border-[#5a3b18] bg-[#4a2f12] text-amber-100'
                  : 'border-[#a97f3c]/50 bg-white/50 text-[#4a2f12]'
              }`}
            >
              {cat} ({patterns.category_counts[cat] ?? 0})
            </button>
          ))}
        </div>

        {visibleRecords.length === 0 ? (
          <p className="text-xs text-[#5d4021]">
            No memories recorded in this category yet. Click &quot;Sync Modules 1, 2 &amp; 3&quot; or add a record above.
          </p>
        ) : (
          <div className="space-y-3">
            {visibleRecords.map((rec) => (
              <div
                key={rec.id}
                className="rounded-xl border border-[#a97f3c]/45 bg-white/65 p-3 text-xs text-[#281b0e]"
              >
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono font-bold text-[#4a2f12]">{rec.memory_uid}</span>
                      <span className="font-bold text-[#2b1a09]">{rec.title}</span>
                      <StatusBadge tone="slate">{rec.category}</StatusBadge>
                      <StatusBadge tone={verificationTone(rec.verification_status)}>
                        {rec.verification_status}
                      </StatusBadge>
                      {rec.user_corrected && <StatusBadge tone="amber">USER CORRECTED</StatusBadge>}
                    </div>
                    <div className="mt-1 font-mono text-[10px] text-[#6d4b23]">
                      Source: {rec.source} · Confidence: {(rec.confidence * 100).toFixed(0)}% ·{' '}
                      {new Date(rec.created_at).toLocaleString()}
                    </div>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <GameButton
                      size="xs"
                      tone="royal"
                      icon={<Edit3 className="h-3 w-3" />}
                      onClick={() => startEditing(rec)}
                    >
                      Inspect / Correct
                    </GameButton>
                    <GameButton
                      size="xs"
                      tone="crimson"
                      icon={<Trash2 className="h-3 w-3" />}
                      onClick={() => void deleteMemory(rec.id)}
                    >
                      Delete
                    </GameButton>
                  </div>
                </div>

                <pre className="mt-2 overflow-x-auto rounded border border-[#a97f3c]/30 bg-[#f6ecd7] p-2 font-mono text-[11px] text-[#3a2511]">
                  {JSON.stringify(rec.content, null, 2)}
                </pre>
                {rec.correction_note && (
                  <p className="mt-1.5 flex items-center gap-1 text-[11px] font-semibold text-amber-800">
                    <AlertTriangle className="h-3.5 w-3.5" />
                    Correction Note: {rec.correction_note}
                  </p>
                )}

                {editingId === rec.id && (
                  <form
                    onSubmit={(e) => void handleSaveEdit(e, rec.id)}
                    className="mt-3 space-y-2 rounded-lg border border-amber-700/40 bg-amber-50 p-3"
                  >
                    <div className="grid gap-2 sm:grid-cols-2">
                      <input
                        type="text"
                        required
                        value={editTitle}
                        onChange={(e) => setEditTitle(e.target.value)}
                        className="rounded border border-amber-700/40 bg-white px-2.5 py-1.5 text-xs"
                      />
                      <select
                        value={editStatus}
                        onChange={(e) => setEditStatus(e.target.value as MemoryVerificationStatus)}
                        className="rounded border border-amber-700/40 bg-white px-2.5 py-1.5 text-xs"
                      >
                        <option value="USER_CONFIRMED_FACT">USER_CONFIRMED_FACT</option>
                        <option value="OBSERVED_OUTCOME">OBSERVED_OUTCOME</option>
                        <option value="AI_RECOMMENDATION">AI_RECOMMENDATION</option>
                        <option value="UNVERIFIED_INFO">UNVERIFIED_INFO</option>
                      </select>
                    </div>
                    <input
                      type="text"
                      value={editCorrectionNote}
                      onChange={(e) => setEditCorrectionNote(e.target.value)}
                      placeholder="Why was this corrected or confirmed?"
                      className="w-full rounded border border-amber-700/40 bg-white px-2.5 py-1.5 text-xs"
                    />
                    <div className="flex gap-2">
                      <GameButton type="submit" size="xs" tone="emerald" loading={isMutating}>
                        Save Correction
                      </GameButton>
                      <GameButton type="button" size="xs" tone="stone" onClick={() => setEditingId(null)}>
                        Cancel
                      </GameButton>
                    </div>
                  </form>
                )}
              </div>
            ))}
          </div>
        )}
      </ParchmentPanel>
    </div>
  );
}
