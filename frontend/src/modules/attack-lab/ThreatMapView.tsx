import { AlertTriangle, Flame, RefreshCw } from 'lucide-react';
import { useWarRoom } from '../../app/WarRoomContext';
import { BattleMapCanvas } from '../../components/game/BattleMapCanvas';
import { StatusBadge } from '../../components/ui/StatusBadge';
import { useVisualLab } from './VisualLabContext';
import { VisualLabHeader } from './VisualLabHeader';
import { VisualProvenanceBadge } from './VisualProvenanceBadge';

export function ThreatMapView() {
  const { setActiveScreen } = useWarRoom();
  const { activeSessionId, sessionDetail, isLabBusy, refreshThreatMap } = useVisualLab();

  const threatMap = sessionDetail?.threat_map ?? null;
  const activeMedia = sessionDetail?.active_media?.media_type === 'image' ? sessionDetail.active_media : null;
  const fallbackFrame =
    sessionDetail?.extracted_frames.find((f) => !f.is_duplicate) ??
    sessionDetail?.extracted_frames[0] ??
    null;
  const bgUrl = activeMedia?.image_url ?? fallbackFrame?.image_url ?? null;

  return (
    <div className="space-y-6">
      <VisualLabHeader subtitle="Screen 3 // Defensive coverage rings, Clan Castle guard trigger range, overlapping DPS zones, and candidate perimeter entries derived from confirmed buildings." />

      {!activeSessionId ? (
        <div className="game-panel-stone p-8 text-center text-xs text-slate-300">
          Select or create a Visual Session first.
        </div>
      ) : (
        <div className="space-y-5">
          <div className="game-panel-stone flex flex-wrap items-center justify-between gap-3 p-4">
            <div className="space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                <StatusBadge tone="blue">
                  Mechanics: {threatMap?.mechanics_version ?? 'coc_home_village_2026.1'}
                </StatusBadge>
                <StatusBadge tone={threatMap && threatMap.confirmed_building_count > 0 ? 'green' : 'amber'}>
                  {threatMap?.confirmed_building_count ?? 0} Confirmed Buildings Mapped
                </StatusBadge>
              </div>
              <p className="text-[11px] text-slate-400">
                {threatMap?.coordinate_projection_note ??
                  'Click Generate Threat Map to compute coverage zones from confirmed detections.'}
              </p>
            </div>
            <div className="flex gap-2">
              <button
                type="button"
                disabled={isLabBusy}
                onClick={() => void refreshThreatMap()}
                className="inline-flex items-center gap-1.5 rounded-lg border-2 border-emerald-300/70 border-b-4 border-b-emerald-900 bg-gradient-to-b from-emerald-400 to-emerald-600 px-3.5 py-1.5 text-xs font-bold text-white shadow hover:brightness-105 disabled:opacity-50"
              >
                <RefreshCw className={`h-3.5 w-3.5 ${isLabBusy ? 'animate-spin' : ''}`} />
                Generate / Refresh Threat Map
              </button>
              <button
                type="button"
                onClick={() => setActiveScreen('army-config')}
                className="rounded-md border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs text-slate-200 hover:border-sky-500/50"
              >
                Configure Army →
              </button>
            </div>
          </div>

          {!threatMap ? (
            <div className="rounded-lg border border-dashed border-slate-700 bg-[#0b1222]/70 p-8 text-center text-xs text-slate-400">
              No threat map generated yet. Click &ldquo;Generate / Refresh Threat Map&rdquo;.
            </div>
          ) : (
            <div className="grid gap-6 lg:grid-cols-12">
              {/* Threat SVG Projection Map */}
              <div className="game-panel-forest space-y-3 p-4 lg:col-span-7">
                <BattleMapCanvas
                  viewportAriaLabel="Threat Projection Tactical Map"
                  imageUrl={bgUrl}
                  imageAlt="Threat Map Background"
                >
                  <svg viewBox="0 0 1000 1000" preserveAspectRatio="none" className="absolute inset-0 h-full w-full">
                    {/* Estimated defensive range circles */}
                    {threatMap.coverage_zones.map((z) => (
                      <g key={z.detection_id}>
                        <circle
                          cx={z.center_x * 1000}
                          cy={z.center_y * 1000}
                          r={z.normalized_max_radius * 1000}
                          fill="rgba(239, 68, 68, 0.08)"
                          stroke="rgba(248, 113, 113, 0.65)"
                          strokeWidth="2"
                          strokeDasharray="6 4"
                        />
                        <circle cx={z.center_x * 1000} cy={z.center_y * 1000} r="8" fill="#10b981" />
                        <text x={z.center_x * 1000 + 10} y={z.center_y * 1000 - 6} fill="#e2e8f0" fontSize="18">
                          {z.label}
                        </text>
                      </g>
                    ))}

                    {/* Overlapping zones */}
                    {threatMap.overlapping_zones.map((ov) => (
                      <circle
                        key={ov.zone_id}
                        cx={ov.center_x * 1000}
                        cy={ov.center_y * 1000}
                        r={ov.radius * 1000}
                        fill="rgba(245, 158, 11, 0.16)"
                        stroke="#f59e0b"
                        strokeWidth="2.5"
                      />
                    ))}

                    {/* Clan Castle Range ONLY when confirmed */}
                    {threatMap.cc_range.available &&
                      threatMap.cc_range.center_x !== null &&
                      threatMap.cc_range.center_y !== null &&
                      threatMap.cc_range.normalized_radius !== null && (
                        <g>
                          <circle
                            cx={threatMap.cc_range.center_x * 1000}
                            cy={threatMap.cc_range.center_y * 1000}
                            r={threatMap.cc_range.normalized_radius * 1000}
                            fill="rgba(56, 189, 248, 0.08)"
                            stroke="#38bdf8"
                            strokeWidth="3"
                            strokeDasharray="10 6"
                          />
                          <text
                            x={threatMap.cc_range.center_x * 1000}
                            y={threatMap.cc_range.center_y * 1000 - 14}
                            fill="#7dd3fc"
                            fontSize="20"
                          >
                            CC Trigger ({threatMap.cc_range.trigger_range_tiles}t)
                          </text>
                        </g>
                      )}

                    {/* Top 3 candidate entry markers */}
                    {threatMap.candidate_entry_zones.slice(0, 3).map((ez, i) => (
                      <g key={ez.zone_id}>
                        <circle
                          cx={ez.entry_x * 1000}
                          cy={ez.entry_y * 1000}
                          r="12"
                          fill={i === 0 ? '#10b981' : '#38bdf8'}
                          stroke="#ffffff"
                          strokeWidth="2"
                        />
                        <text x={ez.entry_x * 1000 + 14} y={ez.entry_y * 1000 + 5} fill="#86efac" fontSize="18">
                          Entry #{i + 1}
                        </text>
                      </g>
                    ))}
                  </svg>
                </BattleMapCanvas>

                {/* Clan Castle & Missing Info Disclosure */}
                <div
                  className={`rounded-md border p-3 text-xs ${
                    threatMap.cc_range.available
                      ? 'border-sky-500/35 bg-sky-500/10 text-sky-100'
                      : 'border-amber-500/35 bg-amber-500/10 text-amber-200'
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <span className="font-semibold">
                      Clan Castle Status: {threatMap.cc_range.status.replace(/_/g, ' ').toUpperCase()}
                    </span>
                    <VisualProvenanceBadge tag={threatMap.cc_range.provenance_tag} />
                  </div>
                  <p className="mt-1 text-[11px]">{threatMap.cc_range.note}</p>
                </div>
              </div>

              {/* Right Details: Overlaps, Entry Zones & Missing Info */}
              <div className="space-y-4 lg:col-span-5">
                {threatMap.missing_information.length > 0 && (
                  <div className="rounded-lg border border-amber-500/35 bg-amber-500/10 p-4">
                    <div className="mb-1.5 flex items-center gap-1.5 text-xs font-semibold text-amber-300">
                      <AlertTriangle className="h-4 w-4" />
                      Uncertain / Missing Base Information
                    </div>
                    <ul className="list-disc space-y-1 pl-4 text-xs text-amber-100/90">
                      {threatMap.missing_information.map((m, idx) => (
                        <li key={idx}>{m}</li>
                      ))}
                    </ul>
                  </div>
                )}

                <div className="game-panel-stone space-y-2.5 p-4">
                  <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-100">
                    <Flame className="h-4 w-4 text-amber-400" />
                    Overlapping Defense Hotspots ({threatMap.overlapping_zones.length})
                  </div>
                  {threatMap.overlapping_zones.length === 0 ? (
                    <p className="text-xs text-slate-500">
                      Confirm 2+ clustered defenses to isolate overlapping DPS pockets.
                    </p>
                  ) : (
                    threatMap.overlapping_zones.map((ov) => (
                      <div key={ov.zone_id} className="rounded border border-slate-800 bg-[#080d1a] p-2.5 text-xs">
                        <div className="flex items-center justify-between">
                          <span className="font-medium text-slate-200">{ov.label}</span>
                          <StatusBadge tone={ov.risk_level === 'extreme' ? 'red' : 'amber'}>
                            {ov.risk_level} ({ov.combined_threat_score})
                          </StatusBadge>
                        </div>
                        <p className="mt-1 text-[11px] text-slate-400">
                          Drivers: {ov.overlapping_defenses.join(', ')}
                        </p>
                      </div>
                    ))
                  )}
                </div>

                <div className="rounded-lg border border-slate-800 bg-[#0b1222]/90 p-4 space-y-2">
                  <div className="text-xs font-semibold text-slate-100">
                    Ranked Entry Approach Sectors (Lowest Perimeter Pressure First)
                  </div>
                  <div className="max-h-60 space-y-1.5 overflow-y-auto">
                    {threatMap.candidate_entry_zones.map((ez) => (
                      <div key={ez.zone_id} className="rounded border border-slate-800 bg-[#080d1a] p-2.5 text-xs">
                        <div className="flex items-center justify-between">
                          <span className="font-medium text-emerald-300">{ez.compass_label}</span>
                          <VisualProvenanceBadge tag={ez.provenance_tag} />
                        </div>
                        <p className="mt-1 text-[11px] text-slate-400">{ez.rationale}</p>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
