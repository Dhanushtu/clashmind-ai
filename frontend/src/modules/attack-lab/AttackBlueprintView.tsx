import { Download, Film, Map, RotateCcw, ZoomIn, ZoomOut } from 'lucide-react';
import { useState, type MouseEvent } from 'react';
import { BattleMapCanvas } from '../../components/game/BattleMapCanvas';
import { StatusBadge } from '../../components/ui/StatusBadge';
import { downloadTextFile, exportAnnotatedBlueprintWebm } from '../../utils/exportUtils';
import { useVisualLab } from './VisualLabContext';
import { VisualLabHeader } from './VisualLabHeader';
import { VisualProvenanceBadge } from './VisualProvenanceBadge';

export function AttackBlueprintView() {
  const {
    activeSessionId,
    sessionDetail,
    selectedStrategyId,
    setSelectedStrategyId,
    isLabBusy,
    refreshBlueprint,
  } = useVisualLab();

  const [zoom, setZoom] = useState(1.0);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const [dragOrigin, setDragOrigin] = useState<{ x: number; y: number } | null>(null);
  const [layersVisible, setLayersVisible] = useState({
    buildings: true,
    threatCoverage: true,
    ccRange: true,
    trapZones: true,
    funnelAndEntry: true,
    mainRoute: true,
    altRoute: true,
    spellMarkers: true,
    heroAndSiege: true,
    riskIndicators: true,
    deployZone: true,
  });
  const [selectedStageOrder, setSelectedStageOrder] = useState<number | null>(null);
  const [webmNotice, setWebmNotice] = useState<string | null>(null);
  const [exportingWebm, setExportingWebm] = useState(false);
  const [inspectedEvidence, setInspectedEvidence] = useState<{
    title: string;
    detail: string;
    provenance: 'VERIFIED_INPUT' | 'DERIVED_RESULT' | 'HYPOTHETICAL_SCENARIO' | 'MISSING_INFORMATION' | 'LLM_GENERATED_CLAIM';
  } | null>(null);

  const strategies = sessionDetail?.strategies ?? [];
  const activeStratId = selectedStrategyId ?? strategies[0]?.id ?? null;
  const blueprint = sessionDetail?.latest_blueprint;
  const blueprintMatchesSelected = Boolean(
    blueprint && activeStratId && blueprint.strategy_id === activeStratId
  );
  const activeMedia = sessionDetail?.active_media?.media_type === 'image' ? sessionDetail.active_media : null;
  const fallbackFrame =
    sessionDetail?.extracted_frames.find((f) => !f.is_duplicate) ??
    sessionDetail?.extracted_frames[0] ??
    null;
  const bgUrl = activeMedia?.image_url ?? fallbackFrame?.image_url ?? null;

  function handleMouseDown(e: MouseEvent<HTMLDivElement>) {
    setDragOrigin({ x: e.clientX - pan.x, y: e.clientY - pan.y });
  }
  function handleMouseMove(e: MouseEvent<HTMLDivElement>) {
    if (!dragOrigin) return;
    setPan({ x: e.clientX - dragOrigin.x, y: e.clientY - dragOrigin.y });
  }
  function handleMouseUp() {
    setDragOrigin(null);
  }

  return (
    <div className="space-y-6">
      <VisualLabHeader subtitle="Screen 8 // Interactive zoomable & pannable Annotated Attack Blueprint overlaid on the original screenshot with toggleable provenance layers." />

      {!activeSessionId ? (
        <div className="game-panel-stone p-8 text-center text-xs text-slate-300">
          Select or create a Visual Session first.
        </div>
      ) : strategies.length === 0 ? (
        <div className="game-panel-stone border-dashed p-8 text-center text-xs text-slate-300">
          Generate a tactical strategy on Screen 5 before rendering the Attack Blueprint.
        </div>
      ) : (
        <div className="space-y-4">
          {/* Controls Strip */}
          <div className="game-wood-bar flex flex-wrap items-center justify-between gap-3 rounded-xl p-4">
            <div className="flex flex-wrap items-center gap-2">
              <select
                aria-label="Blueprint Strategy Selector"
                value={activeStratId ?? ''}
                onChange={(e) => {
                  const sid = Number(e.target.value);
                  setSelectedStrategyId(sid);
                  void refreshBlueprint(sid).catch(() => {});
                }}
                className="rounded border border-slate-700 bg-[#080d1a] px-3 py-1.5 text-xs text-slate-100"
              >
                {strategies.map((s) => (
                  <option key={s.id} value={s.id}>
                    #{s.id} · {s.name}
                  </option>
                ))}
              </select>
              <button
                type="button"
                disabled={isLabBusy || !activeStratId}
                onClick={() => void refreshBlueprint(activeStratId ?? undefined).catch(() => {})}
                className="inline-flex items-center gap-1.5 rounded-lg border-2 border-amber-300/80 border-b-4 border-b-amber-800 bg-gradient-to-b from-amber-300 via-amber-400 to-amber-600 px-3.5 py-1.5 font-game-display text-xs font-bold tracking-wider text-amber-950 uppercase shadow hover:brightness-105 disabled:opacity-40"
              >
                <Map className="h-3.5 w-3.5" />
                Render / Refresh Blueprint
              </button>
              {blueprint && (
                <>
                  <StatusBadge
                    tone={
                      blueprint.validation_status === 'VALID'
                        ? 'green'
                        : blueprint.validation_status === 'INVALID'
                          ? 'red'
                          : 'amber'
                    }
                  >
                    Validator: {blueprint.validation_status}
                  </StatusBadge>
                  <button
                    type="button"
                    onClick={() => {
                      downloadTextFile(
                        JSON.stringify(blueprint, null, 2),
                        `clashmind-blueprint-s${blueprint.session_id}-v${blueprint.blueprint_version}.json`,
                        'application/json'
                      );
                    }}
                    className="inline-flex items-center gap-1 rounded border border-amber-500/40 bg-amber-500/15 px-2.5 py-1.5 text-xs text-amber-100 hover:bg-amber-500/25"
                  >
                    <Download className="h-3.5 w-3.5" />
                    Export Blueprint JSON
                  </button>
                  <button
                    type="button"
                    disabled={exportingWebm}
                    onClick={async () => {
                      setExportingWebm(true);
                      setWebmNotice(null);
                      try {
                        const res = await exportAnnotatedBlueprintWebm(blueprint, bgUrl);
                        setWebmNotice(res.message);
                      } finally {
                        setExportingWebm(false);
                      }
                    }}
                    className="inline-flex items-center gap-1 rounded border border-sky-500/40 bg-sky-500/15 px-2.5 py-1.5 text-xs text-sky-100 hover:bg-sky-500/25 disabled:opacity-50"
                  >
                    <Film className="h-3.5 w-3.5" />
                    {exportingWebm ? 'Rendering WebM...' : 'Export Annotated (.webm)'}
                  </button>
                </>
              )}
            </div>

            <div className="flex items-center gap-1.5">
              <button
                type="button"
                aria-label="Zoom Out"
                onClick={() => setZoom((z) => Math.max(0.75, Number((z - 0.25).toFixed(2))))}
                className="rounded border border-slate-700 bg-[#080d1a] p-1.5 text-slate-300"
              >
                <ZoomOut className="h-3.5 w-3.5" />
              </button>
              <span className="w-12 text-center font-mono text-xs text-slate-300">
                {Math.round(zoom * 100)}%
              </span>
              <button
                type="button"
                aria-label="Zoom In"
                onClick={() => setZoom((z) => Math.min(2.5, Number((z + 0.25).toFixed(2))))}
                className="rounded border border-slate-700 bg-[#080d1a] p-1.5 text-slate-300"
              >
                <ZoomIn className="h-3.5 w-3.5" />
              </button>
              <button
                type="button"
                aria-label="Reset View"
                onClick={() => {
                  setZoom(1.0);
                  setPan({ x: 0, y: 0 });
                }}
                className="rounded border border-slate-700 bg-[#080d1a] p-1.5 text-slate-300"
              >
                <RotateCcw className="h-3.5 w-3.5" />
              </button>
            </div>
          </div>

          {webmNotice && (
            <div role="status" aria-live="polite" className="rounded-lg border border-sky-500/40 bg-sky-950/40 px-4 py-2 text-xs text-sky-100">
              {webmNotice}
            </div>
          )}

          {blueprint && !blueprintMatchesSelected && (
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-amber-500/40 bg-amber-500/10 px-4 py-2 text-xs text-amber-200">
              <span>
                Displayed blueprint belongs to Strategy #{blueprint.strategy_id}, while Strategy #{activeStratId} is selected.
              </span>
              <button
                type="button"
                disabled={isLabBusy || !activeStratId}
                onClick={() => void refreshBlueprint(activeStratId ?? undefined).catch(() => {})}
                className="rounded border border-amber-400/50 bg-amber-500/20 px-2.5 py-1 font-mono text-[11px] text-amber-100 hover:bg-amber-500/30"
              >
                Render Blueprint for #{activeStratId}
              </button>
            </div>
          )}

          {!blueprint ? (
            <div className="rounded-lg border border-dashed border-slate-700 p-8 text-center text-xs text-slate-400">
              Click &ldquo;Render / Refresh Blueprint&rdquo; to assemble interactive map layers.
            </div>
          ) : (
            <div className="grid gap-6 lg:grid-cols-12">
              {/* Interactive Canvas */}
              <div className="game-panel-forest space-y-3 p-4 lg:col-span-8">
                <BattleMapCanvas
                  viewportAriaLabel="Interactive Attack Blueprint Viewport"
                  imageUrl={bgUrl}
                  imageAlt="Annotated Base Blueprint"
                  emptyMessage="Normalized Blueprint Coordinate Grid (No screenshot attached)"
                  zoom={zoom}
                  pan={pan}
                  cursorClassName="cursor-grab active:cursor-grabbing"
                  onMouseDown={handleMouseDown}
                  onMouseMove={handleMouseMove}
                  onMouseUp={handleMouseUp}
                  onMouseLeave={handleMouseUp}
                >
                  <svg viewBox="0 0 1000 1000" preserveAspectRatio="none" className="absolute inset-0 h-full w-full">
                      <defs>
                        <marker id="arrowMain" markerWidth="8" markerHeight="8" refX="6" refY="3" orient="auto">
                          <path d="M0,0 L0,6 L7,3 z" fill="#10b981" />
                        </marker>
                        <marker id="arrowFunnel" markerWidth="7" markerHeight="7" refX="5" refY="3" orient="auto">
                          <path d="M0,0 L0,6 L6,3 z" fill="#38bdf8" />
                        </marker>
                      </defs>

                      {/* Deploy-zone provisional / ONNX boundary perimeter */}
                      {layersVisible.deployZone &&
                        (blueprint.layers.deploy_zone?.no_deploy_polygons ?? []).map((poly, pidx) => (
                          <polygon
                            key={`dz-${pidx}`}
                            points={poly.map((pt) => `${pt[0] * 1000},${pt[1] * 1000}`).join(' ')}
                            fill="rgba(239, 68, 68, 0.05)"
                            stroke="rgba(248, 113, 113, 0.65)"
                            strokeWidth="2"
                            strokeDasharray="4 4"
                          />
                        ))}

                      {/* Defense coverage */}
                      {layersVisible.threatCoverage &&
                        blueprint.layers.threat_coverage.map((z) => (
                          <circle
                            key={`cov-${z.detection_id}`}
                            cx={z.center_x * 1000}
                            cy={z.center_y * 1000}
                            r={z.normalized_max_radius * 1000}
                            fill="rgba(244, 63, 94, 0.06)"
                            stroke="rgba(244, 63, 94, 0.55)"
                            strokeWidth="2"
                            strokeDasharray="6 4"
                          />
                        ))}

                      {/* CC range only when verified */}
                      {layersVisible.ccRange &&
                        blueprint.layers.cc_range.available &&
                        blueprint.layers.cc_range.center_x !== null &&
                        blueprint.layers.cc_range.center_y !== null &&
                        blueprint.layers.cc_range.normalized_radius !== null && (
                          <circle
                            cx={blueprint.layers.cc_range.center_x * 1000}
                            cy={blueprint.layers.cc_range.center_y * 1000}
                            r={blueprint.layers.cc_range.normalized_radius * 1000}
                            fill="rgba(56, 189, 248, 0.07)"
                            stroke="#38bdf8"
                            strokeWidth="2.5"
                            strokeDasharray="10 5"
                          />
                        )}

                      {/* Trap zones (always labeled hypothetical/predicted) */}
                      {layersVisible.trapZones &&
                        blueprint.layers.trap_zones.map((tz) =>
                          tz.region.x !== undefined && tz.region.y !== undefined ? (
                            <g
                              key={`trap-${tz.finding_id}`}
                              className="cursor-pointer"
                              onClick={(ev) => {
                                ev.stopPropagation();
                                setInspectedEvidence({
                                  title: `${tz.trap_classification}`,
                                  detail: tz.risk_explanation,
                                  provenance: tz.provenance_tag,
                                });
                              }}
                            >
                              <circle
                                cx={tz.region.x * 1000}
                                cy={tz.region.y * 1000}
                                r={(tz.region.radius ?? 0.08) * 1000}
                                fill="rgba(245, 158, 11, 0.14)"
                                stroke="#f59e0b"
                                strokeWidth="2.5"
                                strokeDasharray="5 5"
                              />
                              <text x={tz.region.x * 1000 - 40} y={tz.region.y * 1000} fill="#fcd34d" fontSize="16">
                                Predicted Trap?
                              </text>
                            </g>
                          ) : null
                        )}

                      {/* Funnel arrows */}
                      {layersVisible.funnelAndEntry &&
                        blueprint.layers.funnel_arrows.map((fa, i) => (
                          <line
                            key={`fun-${i}`}
                            x1={fa.from.x * 1000}
                            y1={fa.from.y * 1000}
                            x2={fa.to.x * 1000}
                            y2={fa.to.y * 1000}
                            stroke="#38bdf8"
                            strokeWidth="4"
                            markerEnd="url(#arrowFunnel)"
                          />
                        ))}

                      {/* Alternative route */}
                      {layersVisible.altRoute && blueprint.layers.alternative_routes.length >= 2 && (
                        <polyline
                          fill="none"
                          stroke="#94a3b8"
                          strokeWidth="3.5"
                          strokeDasharray="8 6"
                          points={blueprint.layers.alternative_routes
                            .map((p) => `${p.x * 1000},${p.y * 1000}`)
                            .join(' ')}
                        />
                      )}

                      {/* Main route */}
                      {layersVisible.mainRoute && blueprint.layers.main_route.length >= 2 && (
                        <polyline
                          fill="none"
                          stroke="#10b981"
                          strokeWidth="5"
                          markerEnd="url(#arrowMain)"
                          points={blueprint.layers.main_route
                            .map((p) => `${p.x * 1000},${p.y * 1000}`)
                            .join(' ')}
                        />
                      )}

                      {/* Entry Marker */}
                      {layersVisible.funnelAndEntry && (
                        <g
                          className="cursor-pointer"
                          onClick={(ev) => {
                            ev.stopPropagation();
                            setInspectedEvidence({
                              title: blueprint.layers.entry_marker.label,
                              detail: blueprint.layers.entry_marker.evidence,
                              provenance: blueprint.layers.entry_marker.provenance_tag,
                            });
                          }}
                        >
                          <circle
                            cx={blueprint.layers.entry_marker.x * 1000}
                            cy={blueprint.layers.entry_marker.y * 1000}
                            r="16"
                            fill="#10b981"
                            stroke="#ffffff"
                            strokeWidth="3"
                          />
                          <text
                            x={blueprint.layers.entry_marker.x * 1000 + 20}
                            y={blueprint.layers.entry_marker.y * 1000 + 6}
                            fill="#a7f3d0"
                            fontSize="20"
                          >
                            ENTRY
                          </text>
                        </g>
                      )}

                      {/* Spell Markers */}
                      {layersVisible.spellMarkers &&
                        blueprint.layers.spell_markers.map((sp) => (
                          <g
                            key={`sp-${sp.stage_order}`}
                            className="cursor-pointer"
                            onClick={(ev) => {
                              ev.stopPropagation();
                              setInspectedEvidence({
                                title: `${sp.spell_name} x${sp.quantity} (${sp.timing_window})`,
                                detail: sp.reason,
                                provenance: sp.provenance_tag,
                              });
                            }}
                          >
                            <circle
                              cx={sp.target_x * 1000}
                              cy={sp.target_y * 1000}
                              r="18"
                              fill="rgba(56, 189, 248, 0.25)"
                              stroke="#7dd3fc"
                              strokeWidth="2.5"
                            />
                            <text
                              x={sp.target_x * 1000 - 18}
                              y={sp.target_y * 1000 - 22}
                              fill="#bae6fd"
                              fontSize="16"
                            >
                              {sp.spell_name}
                            </text>
                          </g>
                        ))}

                      {/* Confirmed Buildings */}
                      {layersVisible.buildings &&
                        blueprint.layers.buildings.map((b) => (
                          <g
                            key={`bld-${b.detection_id}`}
                            className="cursor-pointer"
                            onClick={(ev) => {
                              ev.stopPropagation();
                              setInspectedEvidence({
                                title: `${b.label} (${Math.round(b.confidence * 100)}%)`,
                                detail: `${b.evidence} [source=${b.detection_source}, status=${b.verification_status}]`,
                                provenance: b.provenance_tag,
                              });
                            }}
                          >
                            <rect
                              x={b.bbox.x * 1000}
                              y={b.bbox.y * 1000}
                              width={b.bbox.w * 1000}
                              height={b.bbox.h * 1000}
                              fill="transparent"
                              stroke={b.verification_status === 'confirmed' ? '#10b981' : '#f59e0b'}
                              strokeWidth="2.5"
                            />
                          </g>
                        ))}

                      {/* Risk Indicators */}
                      {layersVisible.riskIndicators &&
                        (blueprint.layers.risk_indicators ?? []).map((ri) =>
                          ri.region?.x !== undefined && ri.region?.y !== undefined ? (
                            <circle
                              key={`risk-${ri.finding_id}`}
                              cx={ri.region.x * 1000}
                              cy={ri.region.y * 1000}
                              r={(ri.region.radius ?? 0.08) * 1000}
                              fill="rgba(239, 68, 68, 0.12)"
                              stroke="#ef4444"
                              strokeWidth="2"
                              strokeDasharray="4 4"
                            />
                          ) : null
                        )}

                      {/* Siege Path */}
                      {layersVisible.heroAndSiege &&
                        (blueprint.layers.siege_path ?? []).length >= 2 && (
                          <polyline
                            fill="none"
                            stroke="#fbbf24"
                            strokeWidth="4"
                            strokeDasharray="10 4"
                            points={(blueprint.layers.siege_path ?? [])
                              .map((p) => `${p.x * 1000},${p.y * 1000}`)
                              .join(' ')}
                          />
                        )}

                      {/* Hero Deployment Markers */}
                      {layersVisible.heroAndSiege &&
                        (blueprint.layers.hero_markers ?? []).map((hm) => (
                          <g
                            key={`hero-${hm.hero_name}`}
                            className="cursor-pointer"
                            onClick={(ev) => {
                              ev.stopPropagation();
                              setInspectedEvidence({
                                title: `Hero #${hm.order}: ${hm.hero_name} (${hm.role})`,
                                detail: `${hm.timing_window}. ${hm.ability_condition ?? ''}`,
                                provenance: hm.provenance_tag,
                              });
                            }}
                          >
                            <rect
                              x={hm.x * 1000 - 14}
                              y={hm.y * 1000 - 14}
                              width="28"
                              height="28"
                              rx="6"
                              fill="rgba(168, 85, 247, 0.85)"
                              stroke="#fef08a"
                              strokeWidth="2"
                            />
                            <text x={hm.x * 1000 + 18} y={hm.y * 1000 + 4} fill="#fef08a" fontSize="15">
                              {hm.hero_name}
                            </text>
                          </g>
                        ))}
                    </svg>
                </BattleMapCanvas>

                {/* Deployment Step Selector */}
                {(blueprint.layers.deployment_stages ?? []).length > 0 && (
                  <div className="space-y-2 rounded-lg border border-amber-500/30 bg-black/40 p-3">
                    <div className="font-mono text-[10px] font-bold tracking-wider text-amber-300 uppercase">
                      Deployment Stage Stepper
                    </div>
                    <div className="flex flex-wrap gap-1.5">
                      {blueprint.layers.deployment_stages.map((st) => (
                        <button
                          key={st.stage_order}
                          type="button"
                          onClick={() =>
                            setSelectedStageOrder((prev) =>
                              prev === st.stage_order ? null : st.stage_order
                            )
                          }
                          className={`rounded border px-2.5 py-1 font-mono text-[11px] transition ${
                            selectedStageOrder === st.stage_order
                              ? 'border-amber-400 bg-amber-500/25 text-amber-100'
                              : 'border-slate-700 bg-slate-900 text-slate-300 hover:border-amber-400/50'
                          }`}
                        >
                          Stage {st.stage_order}: {st.name}
                        </button>
                      ))}
                    </div>
                    {selectedStageOrder !== null && (
                      <div className="rounded border border-amber-500/25 bg-[#080d1a] p-2.5 text-xs text-slate-200">
                        {(() => {
                          const activeSt = blueprint.layers.deployment_stages.find(
                            (s) => s.stage_order === selectedStageOrder
                          );
                          if (!activeSt) return null;
                          return (
                            <>
                              <div className="font-semibold text-amber-200">
                                {activeSt.name} ({activeSt.timing_window})
                              </div>
                              <p className="mt-0.5 text-[11px] text-slate-300">{activeSt.action}</p>
                            </>
                          );
                        })()}
                      </div>
                    )}
                  </div>
                )}
              </div>

              {/* Right Sidebar: Layer Toggles, Evidence Inspector, Legend */}
              <div className="space-y-4 lg:col-span-4">
                <div className="game-panel-stone space-y-2 p-4">
                  <div className="font-game-display text-xs font-bold tracking-wider text-amber-200 uppercase">
                    Blueprint Layer Toggles
                  </div>
                  {(
                    [
                      ['buildings', 'Building Bounding Boxes'],
                      ['threatCoverage', 'Defense Coverage Radii'],
                      ['ccRange', 'Clan Castle Trigger Radius'],
                      ['trapZones', 'Predicted Trap Zones (Hypothetical)'],
                      ['funnelAndEntry', 'Entry Point & Funnel Arrows'],
                      ['mainRoute', 'Main Attack Route'],
                      ['altRoute', 'Alternative Fallback Route'],
                      ['spellMarkers', 'Ordered Spell Markers'],
                      ['heroAndSiege', 'Hero Deploy & Siege Path'],
                      ['riskIndicators', 'Red Team Risk Hotspots'],
                      ['deployZone', 'Deploy-Zone Boundary Estimate'],
                    ] as const
                  ).map(([key, label]) => (
                    <label key={key} className="flex items-center gap-2 text-xs text-slate-300">
                      <input
                        type="checkbox"
                        checked={layersVisible[key]}
                        onChange={(e) =>
                          setLayersVisible((prev) => ({ ...prev, [key]: e.target.checked }))
                        }
                      />
                      {label}
                    </label>
                  ))}
                </div>

                <div className="game-panel-stone space-y-2 p-4 text-xs">
                  <div className="font-game-display font-bold tracking-wider text-sky-300 uppercase">
                    Selected Annotation Evidence
                  </div>
                  {inspectedEvidence ? (
                    <div className="space-y-1.5 rounded border border-slate-800 bg-[#080d1a] p-3">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-medium text-slate-100">{inspectedEvidence.title}</span>
                        <VisualProvenanceBadge tag={inspectedEvidence.provenance} />
                      </div>
                      <p className="text-[11px] text-slate-300">{inspectedEvidence.detail}</p>
                    </div>
                  ) : (
                    <p className="text-slate-500">
                      Click any building, spell marker, trap zone, or entry point on the blueprint to view its provenance.
                    </p>
                  )}
                </div>

                <div className="game-panel-parchment space-y-1.5 p-4 text-[11px] text-amber-950">
                  <div className="font-game-display font-bold text-amber-950 uppercase">Provenance Legend</div>
                  {blueprint.layers.deploy_zone && (
                    <div className="rounded border border-amber-900/30 bg-white/50 p-2 text-[10px]">
                      <strong>Deploy Zone ({blueprint.layers.deploy_zone.mode}):</strong>{' '}
                      {(blueprint.layers.deploy_zone.warnings ?? []).join(' ') || 'Derived deployable perimeter active.'}
                    </div>
                  )}
                  {Object.entries(blueprint.layers.visual_legend).map(([k, v]) => (
                    <div key={k}>
                      <span className="font-mono font-semibold text-amber-900">{k}:</span> {v}
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
