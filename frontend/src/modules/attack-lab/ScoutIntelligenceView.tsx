import { Check, CheckCheck, Crosshair, Plus, Trash2 } from 'lucide-react';
import { useState, type MouseEvent } from 'react';
import { useWarRoom } from '../../app/WarRoomContext';
import { BattleMapCanvas } from '../../components/game/BattleMapCanvas';
import { StatusBadge } from '../../components/ui/StatusBadge';
import { visualLabApi } from '../../services/api';
import type { ObservationStatus, SimilarBaseSearchResponse } from '../../types/warRoom';
import { COC_BUILDING_OPTIONS, useVisualLab } from './VisualLabContext';
import { VisualLabHeader } from './VisualLabHeader';
import { VisualProvenanceBadge } from './VisualProvenanceBadge';

export function ScoutIntelligenceView() {
  const { setActiveScreen } = useWarRoom();
  const {
    activeSessionId,
    sessionDetail,
    capabilities,
    isLabBusy,
    analyzeVisual,
    addManualDetection,
    updateDetection,
    removeDetection,
    confirmDetections,
  } = useVisualLab();

  const [placeMode, setPlaceMode] = useState(true);
  const [newClass, setNewClass] = useState('scattershot');
  const [newLabel, setNewLabel] = useState('');
  const [boxSize, setBoxSize] = useState(0.08);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [editClass, setEditClass] = useState('scattershot');
  const [editLabel, setEditLabel] = useState('');
  const [editObsStatus, setEditObsStatus] = useState<ObservationStatus>('CONFIRMED');
  const [editLevel, setEditLevel] = useState('');
  const [editNotes, setEditNotes] = useState('');
  const [similarResult, setSimilarResult] = useState<SimilarBaseSearchResponse | null>(null);
  const [similarBusy, setSimilarBusy] = useState(false);

  const yoloAdapter = capabilities?.available_adapters?.find(
    (a) => a.adapter_id === 'coc_base_rec_yolov8s_apache2'
  );

  const [prevSessKey, setPrevSessKey] = useState(activeSessionId);
  if (activeSessionId !== prevSessKey) {
    setPrevSessKey(activeSessionId);
    setSelectedId(null);
  }

  const activeMedia = sessionDetail?.active_media?.media_type === 'image' ? sessionDetail.active_media : null;
  const fallbackFrame = sessionDetail?.extracted_frames.find((f) => !f.is_duplicate) ?? sessionDetail?.extracted_frames[0] ?? null;
  const bgUrl = activeMedia?.image_url ?? fallbackFrame?.image_url ?? null;
  const detections = sessionDetail?.detections ?? [];
  const selectedDet = detections.find((d) => d.id === selectedId) ?? null;

  async function handleCanvasClick(e: MouseEvent<HTMLDivElement>) {
    if (!placeMode || !activeSessionId) return;
    const rect = e.currentTarget.getBoundingClientRect();
    if (rect.width <= 0 || rect.height <= 0) return;
    const cx = Math.max(0.04, Math.min(0.96, (e.clientX - rect.left) / rect.width));
    const cy = Math.max(0.04, Math.min(0.96, (e.clientY - rect.top) / rect.height));
    const half = boxSize / 2;
    const bx = Math.max(0.0, Math.min(0.99 - boxSize, cx - half));
    const by = Math.max(0.0, Math.min(0.99 - boxSize, cy - half));

    try {
      await addManualDetection({
        building_class: newClass,
        label: newLabel.trim() || undefined,
        bbox_x: Number(bx.toFixed(4)),
        bbox_y: Number(by.toFixed(4)),
        bbox_w: Number(boxSize.toFixed(4)),
        bbox_h: Number(boxSize.toFixed(4)),
        notes: 'Placed manually on Scout Intelligence canvas',
      });
      setNewLabel('');
    } catch {
      // VisualLabContext captures labError
    }
  }

  return (
    <div className="space-y-6">
      <VisualLabHeader subtitle="Screen 2 // Inspect normalized bounding boxes, reclassify proposals honestly, click-to-place missed buildings, and save verified layouts." />

      {!activeSessionId ? (
        <div className="game-panel-stone p-8 text-center text-xs text-slate-300">
          Select or create a Visual Session on Screen 1 first.
        </div>
      ) : (
        <div className="grid gap-6 lg:grid-cols-12">
          {/* Interactive Base Screenshot Overlay */}
          <div className="game-panel-forest space-y-3 p-4 lg:col-span-7">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <StatusBadge tone="blue">{detections.length} Detections</StatusBadge>
                <StatusBadge tone="green">
                  {detections.filter((d) => d.verification_status === 'confirmed').length} Confirmed
                </StatusBadge>
                {sessionDetail?.confirmed_layout && (
                  <StatusBadge tone="green">
                    Snapshot v{sessionDetail.confirmed_layout.layout_version} Saved
                  </StatusBadge>
                )}
              </div>
              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  disabled={isLabBusy}
                  onClick={() => void analyzeVisual(true, 'opencv_honest')}
                  className="rounded border border-slate-700 bg-slate-900 px-2.5 py-1 text-xs text-slate-200 hover:border-sky-500/50"
                >
                  Re-run OpenCV Proposals
                </button>
                {yoloAdapter?.available && (
                  <button
                    type="button"
                    disabled={isLabBusy}
                    onClick={() => void analyzeVisual(true, 'coc_base_rec_yolov8s_apache2')}
                    className="rounded border border-sky-500/50 bg-sky-500/20 px-2.5 py-1 text-xs text-sky-100 hover:bg-sky-500/30"
                  >
                    Run Apache-2.0 YOLOv8s (TH12)
                  </button>
                )}
                <button
                  type="button"
                  disabled={isLabBusy || similarBusy}
                  onClick={async () => {
                    if (!activeSessionId) return;
                    setSimilarBusy(true);
                    try {
                      const res = await visualLabApi.findSimilarBases(activeSessionId, 5);
                      setSimilarResult(res);
                    } finally {
                      setSimilarBusy(false);
                    }
                  }}
                  className="rounded border border-amber-500/50 bg-amber-500/15 px-2.5 py-1 text-xs text-amber-100 hover:bg-amber-500/25"
                >
                  {similarBusy ? 'Matching Layouts...' : 'Find Similar Bases'}
                </button>
                <button
                  type="button"
                  disabled={isLabBusy || detections.every((d) => d.building_class === 'unclassified_structure')}
                  onClick={() => void confirmDetections()}
                  className="inline-flex items-center gap-1.5 rounded-lg border-2 border-emerald-300/70 border-b-4 border-b-emerald-900 bg-gradient-to-b from-emerald-400 to-emerald-600 px-3 py-1 text-xs font-bold text-white shadow hover:brightness-105 disabled:opacity-40"
                >
                  <CheckCheck className="h-3.5 w-3.5" />
                  Confirm Classified &amp; Save Layout
                </button>
              </div>
            </div>

            {/* Toolbar for click-to-place missed building */}
            <div className="flex flex-wrap items-center gap-2 rounded border border-slate-800 bg-[#080d1a] p-2.5 text-xs">
              <button
                type="button"
                onClick={() => setPlaceMode((v) => !v)}
                className={`inline-flex items-center gap-1.5 rounded border px-2.5 py-1 ${
                  placeMode
                    ? 'border-emerald-500/50 bg-emerald-500/20 text-emerald-100'
                    : 'border-slate-700 bg-slate-900 text-slate-400'
                }`}
              >
                <Crosshair className="h-3.5 w-3.5" />
                {placeMode ? 'Click Map to Add ON' : 'Click Map to Add OFF'}
              </button>
              <select
                aria-label="New Building Class"
                value={newClass}
                onChange={(e) => setNewClass(e.target.value)}
                className="rounded border border-slate-700 bg-slate-900 px-2 py-1 text-xs text-slate-100"
              >
                {COC_BUILDING_OPTIONS.filter((o) => o.value !== 'unclassified_structure').map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
              <input
                type="text"
                placeholder="Optional label (e.g. North Scatter)"
                value={newLabel}
                onChange={(e) => setNewLabel(e.target.value)}
                className="w-40 rounded border border-slate-700 bg-slate-900 px-2 py-1 text-xs text-slate-200"
              />
              <label className="flex items-center gap-1 font-mono text-[10px] text-slate-400">
                Box:
                <input
                  type="number"
                  step="0.02"
                  min="0.03"
                  max="0.25"
                  value={boxSize}
                  onChange={(e) => setBoxSize(Number(e.target.value))}
                  className="w-14 rounded border border-slate-700 bg-slate-900 px-1 py-0.5 text-xs text-slate-200"
                />
              </label>
            </div>

            {/* Normalized Image Canvas */}
            <BattleMapCanvas
              viewportAriaLabel="Scout Base Interactive Canvas"
              imageUrl={bgUrl}
              imageAlt="Enemy base screenshot"
              emptyMessage="No screenshot uploaded yet — you can still click grid coordinates or upload on Screen 1."
              cursorClassName={placeMode ? 'cursor-crosshair' : 'cursor-default'}
              onClick={(e) => void handleCanvasClick(e)}
            >
              {detections.map((d) => {
                const isSelected = d.id === selectedId;
                const borderStyle =
                  d.verification_status === 'confirmed'
                    ? 'border-emerald-400 bg-emerald-500/15'
                    : d.building_class === 'unclassified_structure'
                      ? 'border-amber-400 border-dashed bg-amber-500/10'
                      : 'border-sky-400 bg-sky-500/15';
                return (
                  <button
                    key={d.id}
                    type="button"
                    onClick={(ev) => {
                      ev.stopPropagation();
                      setSelectedId(d.id);
                      setEditClass(d.building_class);
                      setEditLabel(d.label);
                      setEditObsStatus(d.observation_status ?? 'UNCERTAIN');
                      setEditLevel(d.estimated_level !== null && d.estimated_level !== undefined ? String(d.estimated_level) : '');
                      setEditNotes(d.notes ?? '');
                    }}
                    style={{
                      left: `${d.bbox_x * 100}%`,
                      top: `${d.bbox_y * 100}%`,
                      width: `${d.bbox_w * 100}%`,
                      height: `${d.bbox_h * 100}%`,
                    }}
                    className={`absolute border-2 transition ${borderStyle} ${
                      isSelected ? 'ring-2 ring-white' : ''
                    }`}
                  >
                    <span className="absolute -top-5 left-0 rounded bg-slate-950/90 px-1 font-mono text-[10px] whitespace-nowrap text-slate-100">
                      {d.label} ({Math.round(d.confidence * 100)}%)
                    </span>
                  </button>
                );
              })}
            </BattleMapCanvas>

            <div className="rounded border border-slate-800 bg-[#080d1a] p-2.5 text-[11px] text-slate-400">
              Detector Mode: <span className="font-mono text-slate-200">{capabilities?.detector_mode}</span> ·{' '}
              Confirmed detections are stored separately from automated OpenCV ROI proposals inside{' '}
              <code className="font-mono text-sky-300">user_confirmed_layouts</code>.
            </div>
          </div>

          {/* Right Panel: Detection Inspector & Quick Manual Entry */}
          <div className="game-panel-stone space-y-4 p-4 lg:col-span-5">
            {selectedDet ? (
              <div className="space-y-3 rounded border border-sky-500/35 bg-[#080d1a] p-3.5">
                <div className="flex items-center justify-between">
                  <div className="text-xs font-semibold text-slate-100">
                    Edit Detection #{selectedDet.id}
                  </div>
                  <VisualProvenanceBadge tag={selectedDet.provenance_tag} />
                </div>
                <div className="font-mono text-[10px] text-slate-400">
                  Source: {selectedDet.detection_source} · Status: {selectedDet.verification_status} · Center: (
                  {selectedDet.center_x}, {selectedDet.center_y})
                </div>
                <div>
                  <label htmlFor="scout-edit-class" className="mb-1 block text-[11px] text-slate-400">Assign / Correct Class</label>
                  <select
                    id="scout-edit-class"
                    aria-label="Edit Building Class"
                    value={editClass}
                    onChange={(e) => setEditClass(e.target.value)}
                    className="w-full rounded border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-xs text-slate-100"
                  >
                    {COC_BUILDING_OPTIONS.map((opt) => (
                      <option key={opt.value} value={opt.value}>
                        {opt.label}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="grid grid-cols-2 gap-2">
                  <div>
                    <label htmlFor="scout-edit-label" className="mb-1 block text-[11px] text-slate-400">Label</label>
                    <input
                      id="scout-edit-label"
                      type="text"
                      aria-label="Edit Building Label"
                      value={editLabel}
                      onChange={(e) => setEditLabel(e.target.value)}
                      placeholder="Building label"
                      className="w-full rounded border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-xs text-slate-100"
                    />
                  </div>
                  <div>
                    <label htmlFor="scout-edit-level" className="mb-1 block text-[11px] text-slate-400">Est. Level (Optional)</label>
                    <input
                      id="scout-edit-level"
                      type="number"
                      min={1}
                      max={25}
                      aria-label="Edit Estimated Level"
                      value={editLevel}
                      onChange={(e) => setEditLevel(e.target.value)}
                      placeholder="1-25"
                      className="w-full rounded border border-slate-700 bg-slate-900 px-2.5 py-1.5 font-mono text-xs text-slate-100"
                    />
                  </div>
                </div>
                <div className="grid grid-cols-4 gap-1.5 font-mono text-[10px] text-slate-300">
                  <button
                    type="button"
                    onClick={() =>
                      void updateDetection(selectedDet.id, { bbox_x: Math.max(0, Number((selectedDet.bbox_x - 0.02).toFixed(4))) }).catch(() => {})
                    }
                    className="rounded border border-slate-700 px-2 py-1 hover:border-sky-500"
                  >
                    ← Left
                  </button>
                  <button
                    type="button"
                    onClick={() =>
                      void updateDetection(selectedDet.id, {
                        bbox_x: Math.min(Number((1 - selectedDet.bbox_w).toFixed(4)), Number((selectedDet.bbox_x + 0.02).toFixed(4))),
                      }).catch(() => {})
                    }
                    className="rounded border border-slate-700 px-2 py-1 hover:border-sky-500"
                  >
                    Right →
                  </button>
                  <button
                    type="button"
                    onClick={() =>
                      void updateDetection(selectedDet.id, { bbox_y: Math.max(0, Number((selectedDet.bbox_y - 0.02).toFixed(4))) }).catch(() => {})
                    }
                    className="rounded border border-slate-700 px-2 py-1 hover:border-sky-500"
                  >
                    ↑ Up
                  </button>
                  <button
                    type="button"
                    onClick={() =>
                      void updateDetection(selectedDet.id, {
                        bbox_y: Math.min(Number((1 - selectedDet.bbox_h).toFixed(4)), Number((selectedDet.bbox_y + 0.02).toFixed(4))),
                      }).catch(() => {})
                    }
                    className="rounded border border-slate-700 px-2 py-1 hover:border-sky-500"
                  >
                    Down ↓
                  </button>
                </div>
                <div className="grid grid-cols-2 gap-2">
                  <input
                    type="text"
                    value={editNotes}
                    onChange={(e) => setEditNotes(e.target.value)}
                    placeholder="Optional inspection note"
                    className="w-full rounded border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-xs text-slate-200"
                  />
                  <select
                    aria-label="Edit Observation Status"
                    value={editObsStatus}
                    onChange={(e) => setEditObsStatus(e.target.value as ObservationStatus)}
                    className="w-full rounded border border-slate-700 bg-slate-950 px-2.5 py-1.5 font-mono text-[11px] text-slate-200"
                  >
                    <option value="CONFIRMED">Obs: CONFIRMED</option>
                    <option value="PROBABLE">Obs: PROBABLE</option>
                    <option value="INFERRED">Obs: INFERRED</option>
                    <option value="UNCERTAIN">Obs: UNCERTAIN</option>
                    <option value="OBSCURED">Obs: OBSCURED</option>
                  </select>
                </div>
                <div className="flex flex-wrap gap-2">
                  <button
                    type="button"
                    disabled={isLabBusy || editClass === 'unclassified_structure'}
                    onClick={() =>
                      void updateDetection(selectedDet.id, {
                        building_class: editClass,
                        label: editLabel.trim() || undefined,
                        verification_status: 'confirmed',
                        observation_status: editObsStatus === 'UNCERTAIN' ? 'CONFIRMED' : editObsStatus,
                        estimated_level: editLevel.trim() ? Number(editLevel) : undefined,
                        notes: editNotes || undefined,
                      }).catch(() => {})
                    }
                    className="inline-flex items-center gap-1 rounded border border-emerald-500/50 bg-emerald-500/20 px-3 py-1 text-xs text-emerald-100 disabled:opacity-40"
                  >
                    <Check className="h-3.5 w-3.5" />
                    Save &amp; Confirm
                  </button>
                  <button
                    type="button"
                    disabled={isLabBusy}
                    onClick={() => {
                      void removeDetection(selectedDet.id).catch(() => {});
                      setSelectedId(null);
                    }}
                    className="inline-flex items-center gap-1 rounded border border-rose-500/40 bg-rose-500/15 px-3 py-1 text-xs text-rose-200"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                    Remove
                  </button>
                </div>
              </div>
            ) : (
              <div className="rounded border border-slate-800 bg-[#080d1a] p-3 text-xs text-slate-400">
                Click any bounding box on the screenshot to inspect, reclassify, nudge coordinates, or confirm/remove it.
              </div>
            )}

            {/* Quick Explicit Coordinate Add (also helpful for keyboard/test automation) */}
            <div className="space-y-2 rounded border border-slate-800 bg-[#080d1a] p-3">
              <div className="text-xs font-medium text-slate-200">Quick Center Placement</div>
              <div className="flex gap-2">
                <button
                  type="button"
                  disabled={isLabBusy}
                  onClick={() =>
                    void addManualDetection({
                      building_class: newClass,
                      label: newLabel.trim() || undefined,
                      bbox_x: 0.46,
                      bbox_y: 0.46,
                      bbox_w: 0.08,
                      bbox_h: 0.08,
                      notes: 'Quick center add',
                    })
                  }
                  className="inline-flex items-center gap-1.5 rounded border border-sky-500/40 bg-sky-500/15 px-3 py-1 text-xs text-sky-100"
                >
                  <Plus className="h-3.5 w-3.5" />
                  Add {COC_BUILDING_OPTIONS.find((c) => c.value === newClass)?.label} at Center
                </button>
                <button
                  type="button"
                  onClick={() => setActiveScreen('threat-map')}
                  className="rounded border border-emerald-500/40 bg-emerald-500/10 px-3 py-1 text-xs text-emerald-200"
                >
                  Threat Map →
                </button>
              </div>
            </div>

            {/* Detection Table */}
            <div className="max-h-72 space-y-1.5 overflow-y-auto">
              {detections.length === 0 ? (
                <p className="text-xs text-slate-500">
                  No detections yet. Click on the base map or run OpenCV proposals.
                </p>
              ) : (
                detections.map((d) => (
                  <button
                    key={d.id}
                    type="button"
                    onClick={() => {
                      setSelectedId(d.id);
                      setEditClass(d.building_class);
                      setEditLabel(d.label);
                      setEditObsStatus(d.observation_status ?? 'UNCERTAIN');
                      setEditLevel(d.estimated_level !== null && d.estimated_level !== undefined ? String(d.estimated_level) : '');
                      setEditNotes(d.notes ?? '');
                    }}
                    className={`flex w-full cursor-pointer items-center justify-between rounded border px-2.5 py-2 text-left text-xs ${
                      selectedId === d.id
                        ? 'border-sky-500/60 bg-sky-500/10'
                        : 'border-slate-800 bg-[#080d1a] hover:border-slate-700'
                    }`}
                  >
                    <div>
                      <div className="flex items-center gap-1.5 font-medium text-slate-200">
                        <span>{d.label}</span>
                        <span className="rounded bg-black/50 px-1.5 py-0.5 font-mono text-[9px] text-amber-300">
                          {d.observation_status ?? 'UNCERTAIN'}
                        </span>
                        {d.frame_timestamp_seconds != null && (
                          <span className="rounded bg-sky-500/20 px-1 font-mono text-[9px] text-sky-200">
                            @{d.frame_timestamp_seconds}s
                          </span>
                        )}
                      </div>
                      <div className="font-mono text-[10px] text-slate-400">
                        {d.detection_source} · ({d.center_x}, {d.center_y}) · conf {Math.round(d.confidence * 100)}%
                      </div>
                    </div>
                    <VisualProvenanceBadge tag={d.provenance_tag} />
                  </button>
                ))
              )}
            </div>
          </div>

          {/* 11-Point Structured Scout Intelligence Report */}
          {sessionDetail?.latest_scout_report && (
            <div className="game-panel-parchment space-y-3 p-5 text-xs text-amber-950 lg:col-span-12">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-amber-900/25 pb-2">
                <div>
                  <h3 className="font-game-display text-sm font-bold tracking-wider uppercase">
                    Scout Intelligence Report
                  </h3>
                  <p className="font-mono text-[11px] text-amber-900">
                    Provider: {sessionDetail.latest_scout_report.provider_used} · Status:{' '}
                    {sessionDetail.latest_scout_report.analysis_status}
                  </p>
                </div>
                <StatusBadge tone="amber">
                  TH: {sessionDetail.latest_scout_report.report.town_hall?.found ? sessionDetail.latest_scout_report.report.town_hall.status : 'UNCONFIRMED'}
                </StatusBadge>
              </div>
              <div className="grid gap-4 md:grid-cols-3">
                <div className="space-y-1.5 rounded border border-amber-900/20 bg-white/40 p-3">
                  <div className="font-semibold text-amber-950">Base Symmetry &amp; Walls</div>
                  <p>{sessionDetail.latest_scout_report.report.symmetry_and_layout}</p>
                  <p className="text-[11px] text-amber-900">
                    {sessionDetail.latest_scout_report.report.wall_and_compartments}
                  </p>
                </div>
                <div className="space-y-1.5 rounded border border-amber-900/20 bg-white/40 p-3">
                  <div className="font-semibold text-amber-950">Entry &amp; Funnel Candidates</div>
                  <ul className="list-disc space-y-0.5 pl-4 text-[11px]">
                    {(sessionDetail.latest_scout_report.report.possible_entry_directions ?? []).map((e, i) => (
                      <li key={i}>{e}</li>
                    ))}
                    {(sessionDetail.latest_scout_report.report.funnel_opportunities ?? []).map((f, i) => (
                      <li key={`f-${i}`}>{f}</li>
                    ))}
                  </ul>
                </div>
                <div className="space-y-1.5 rounded border border-amber-900/20 bg-white/40 p-3">
                  <div className="font-semibold text-amber-950">Uncertain Areas &amp; Limitations</div>
                  <ul className="list-disc space-y-0.5 pl-4 text-[11px]">
                    {(sessionDetail.latest_scout_report.report.limitations ?? []).map((l, i) => (
                      <li key={i}>{l}</li>
                    ))}
                  </ul>
                </div>
              </div>
            </div>
          )}

          {/* Similar-Base Procrustes Retrieval Panel */}
          {similarResult && (
            <div className="game-panel-stone space-y-2 p-4 text-xs lg:col-span-12">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <span className="font-game-display font-bold tracking-wider text-amber-200 uppercase">
                    Similar-Base Layout Retrieval (Hungarian + Procrustes)
                  </span>
                  <div className="font-mono text-[10px] text-slate-400">
                    {similarResult.dataset_provenance} · {similarResult.reference_count} reference layouts
                  </div>
                </div>
                <StatusBadge tone={similarResult.status === 'MATCHED' ? 'green' : 'amber'}>
                  {similarResult.status}
                </StatusBadge>
              </div>
              {similarResult.matches.length === 0 ? (
                <p className="text-slate-300">{similarResult.limitations.join(' ')}</p>
              ) : (
                <div className="grid gap-2 md:grid-cols-3">
                  {similarResult.matches.map((m) => (
                    <div key={m.reference_id} className="rounded border border-slate-700 bg-[#080d1a] p-2.5">
                      <div className="flex items-center justify-between font-mono text-amber-200">
                        <span>{m.reference_id}</span>
                        <span>Sim {(m.similarity_score * 100).toFixed(1)}%</span>
                      </div>
                      <div className="mt-1 font-mono text-[10px] text-slate-400">
                        Matched defenses: {m.matched_defenses_count}/{m.query_mappable_count} · Procrustes disparity: {m.disparity}
                      </div>
                    </div>
                  ))}
                </div>
              )}
              <div className="font-mono text-[10px] text-slate-400">
                {similarResult.limitations.join(' · ')}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
