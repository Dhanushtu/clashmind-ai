import {
  Camera,
  CheckCircle2,
  Crop,
  FileVideo,
  Plus,
  Radio,
  RotateCw,
  ScanSearch,
  Upload,
} from 'lucide-react';
import { useRef, useState, type DragEvent, type FormEvent } from 'react';
import { useWarRoom } from '../../app/WarRoomContext';
import { StatusBadge } from '../../components/ui/StatusBadge';
import { compressImageForUpload } from '../../utils/imageCompression';
import { useVisualLab } from './VisualLabContext';
import { VisualLabHeader } from './VisualLabHeader';

export function VisualWarRoomView() {
  const { targets, setActiveScreen } = useWarRoom();
  const {
    sessions,
    activeSessionId,
    setActiveSessionId,
    sessionDetail,
    capabilities,
    uploadProgress,
    lastAnalyzeDisclosure,
    isLabBusy,
    createSession,
    uploadScreenshot,
    transformScreenshot,
    uploadVideo,
    processVideo,
    analyzeVisual,
  } = useVisualLab();

  const [title, setTitle] = useState('Enemy War Base Visual Scan');
  const [selectedTargetId, setSelectedTargetId] = useState<string>('');
  const [inputMode, setInputMode] = useState<'screenshot' | 'video' | 'live_stream'>('screenshot');
  const [isDragging, setIsDragging] = useState(false);
  const [localError, setLocalError] = useState<string | null>(null);
  const [sampleFps, setSampleFps] = useState(1.0);
  const [maxFrames, setMaxFrames] = useState(10);

  const imageInputRef = useRef<HTMLInputElement | null>(null);
  const videoInputRef = useRef<HTMLInputElement | null>(null);

  async function handleCreateSession(e: FormEvent) {
    e.preventDefault();
    setLocalError(null);
    if (title.trim().length < 2) {
      setLocalError('Session title must be at least 2 characters.');
      return;
    }
    await createSession({
      title: title.trim(),
      enemy_target_id: selectedTargetId ? Number(selectedTargetId) : null,
      input_mode: inputMode,
    });
  }

  function validateAndUploadScreenshot(file: File) {
    setLocalError(null);
    const allowed = ['image/png', 'image/jpeg', 'image/webp'];
    if (file.type && !allowed.includes(file.type)) {
      setLocalError(`Unsupported image MIME type (${file.type}). Use PNG, JPG, or WEBP.`);
      return;
    }
    if (file.size > 12 * 1024 * 1024) {
      setLocalError('Screenshot exceeds 12 MB upload limit.');
      return;
    }
    void compressImageForUpload(file).then((optimized) => uploadScreenshot(optimized));
  }

  function validateAndUploadVideo(file: File) {
    setLocalError(null);
    if (file.size > 80 * 1024 * 1024) {
      setLocalError('Video exceeds 80 MB upload limit.');
      return;
    }
    void uploadVideo(file);
  }

  function handleProcessVideo() {
    setLocalError(null);
    if (!Number.isFinite(sampleFps) || sampleFps < 0.2 || sampleFps > 5.0) {
      setLocalError('Sample FPS must be between 0.2 and 5.0.');
      return;
    }
    if (!Number.isInteger(maxFrames) || maxFrames < 1 || maxFrames > 24) {
      setLocalError('Max Frames must be an integer between 1 and 24.');
      return;
    }
    void processVideo(sampleFps, maxFrames).catch(() => {});
  }

  function handleDrop(e: DragEvent<HTMLDivElement>) {
    e.preventDefault();
    setIsDragging(false);
    const file = e.dataTransfer.files?.[0];
    if (!file) return;
    if (inputMode === 'video') {
      validateAndUploadVideo(file);
    } else {
      validateAndUploadScreenshot(file);
    }
  }

  const activeImage = sessionDetail?.active_media?.media_type === 'image' ? sessionDetail.active_media : null;
  const activeVideo = sessionDetail?.media_assets.find((m) => m.media_type === 'video') ?? null;

  return (
    <div className="space-y-6">
      <VisualLabHeader subtitle="Screen 1 // Ingest an enemy base screenshot, raid replay video, or launch live screen capture scoped to a specific War and Enemy Target." />

      {/* Session Creator + Selector */}
      <div className="grid gap-6 lg:grid-cols-12">
        <form
          onSubmit={(e) => void handleCreateSession(e)}
          className="game-panel-forest space-y-4 p-5 lg:col-span-5"
        >
          <div className="flex items-center justify-between">
            <h2 className="font-game-display text-base font-bold tracking-wider text-amber-200 uppercase">
              Create Visual Analysis Session
            </h2>
            <StatusBadge tone="blue">WAR-ISOLATED</StatusBadge>
          </div>
          {localError && (
            <p className="rounded border border-rose-500/40 bg-rose-500/10 px-3 py-2 text-xs text-rose-200">
              {localError}
            </p>
          )}
          <div>
            <label htmlFor="vis-session-title" className="mb-1 block text-xs text-slate-400">
              Session Title
            </label>
            <input
              id="vis-session-title"
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              className="w-full rounded-md border border-slate-700 bg-[#080d1a] px-3 py-2 text-xs text-slate-100 focus:border-emerald-500 focus:outline-none"
              placeholder="e.g. Target #1 Anti-2 Box Base"
            />
          </div>
          <div>
            <label htmlFor="vis-target-select" className="mb-1 block text-xs text-slate-400">
              Enemy Target Link (Optional)
            </label>
            <select
              id="vis-target-select"
              value={selectedTargetId}
              onChange={(e) => setSelectedTargetId(e.target.value)}
              className="w-full rounded-md border border-slate-700 bg-[#080d1a] px-3 py-2 font-mono text-xs text-slate-200 focus:border-emerald-500 focus:outline-none"
            >
              <option value="">-- War-level standalone scan --</option>
              {targets.map((t) => (
                <option key={t.id} value={t.id}>
                  #{t.map_position} {t.name} (TH{t.town_hall})
                </option>
              ))}
            </select>
          </div>

          <button
            type="submit"
            disabled={isLabBusy}
            className="inline-flex w-full items-center justify-center gap-2 rounded-lg border-2 border-amber-300/80 border-b-4 border-b-amber-800 bg-gradient-to-b from-amber-300 via-amber-400 to-amber-600 px-4 py-2 font-game-display text-xs font-bold tracking-wider text-amber-950 uppercase shadow-md transition hover:brightness-105 disabled:opacity-50"
          >
            <Plus className="h-4 w-4" />
            Create Visual Session
          </button>

          {sessions.length > 0 && (
            <div className="border-t border-slate-800 pt-3">
              <div className="mb-2 font-mono text-[10px] tracking-wider text-slate-500 uppercase">
                Saved Sessions ({sessions.length})
              </div>
              <div className="max-h-40 space-y-1.5 overflow-y-auto">
                {sessions.map((s) => (
                  <button
                    key={s.id}
                    type="button"
                    onClick={() => setActiveSessionId(s.id)}
                    className={`flex w-full items-center justify-between rounded border px-2.5 py-1.5 text-left text-xs ${
                      activeSessionId === s.id
                        ? 'border-emerald-500/50 bg-emerald-500/15 text-emerald-100'
                        : 'border-slate-800 bg-[#080d1a] text-slate-300 hover:border-slate-700'
                    }`}
                  >
                    <span className="truncate">
                      #{s.id} · {s.title}
                    </span>
                    <StatusBadge tone="slate">{s.status}</StatusBadge>
                  </button>
                ))}
              </div>
            </div>
          )}
        </form>

        {/* Input Mode Workspace */}
        <div className="game-panel-stone space-y-4 p-5 lg:col-span-7">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="font-game-display text-base font-bold tracking-wider text-amber-200 uppercase">
              Enemy Base Visual Input Mode
            </h2>
            <div className="flex flex-wrap gap-1.5">
              {(
                [
                  { id: 'screenshot', label: 'Screenshot Upload', icon: <Camera className="h-3.5 w-3.5" /> },
                  { id: 'video', label: 'Video Upload', icon: <FileVideo className="h-3.5 w-3.5" /> },
                  { id: 'live_stream', label: 'Live Screen Share', icon: <Radio className="h-3.5 w-3.5" /> },
                ] as const
              ).map((tab) => (
                <button
                  key={tab.id}
                  type="button"
                  onClick={() => setInputMode(tab.id)}
                  className={`inline-flex items-center gap-1.5 rounded-md border px-3 py-1.5 text-xs ${
                    inputMode === tab.id
                      ? 'border-sky-500/50 bg-sky-500/20 text-sky-100'
                      : 'border-slate-700 bg-[#080d1a] text-slate-400 hover:text-slate-200'
                  }`}
                >
                  {tab.icon}
                  {tab.label}
                </button>
              ))}
            </div>
          </div>

          {!activeSessionId ? (
            <div className="rounded-lg border border-dashed border-slate-700 p-8 text-center text-xs text-slate-400">
              Create or select a Visual Session on the left before uploading base media.
            </div>
          ) : inputMode === 'screenshot' ? (
            <div className="space-y-4">
              <div
                onDragOver={(e) => {
                  e.preventDefault();
                  setIsDragging(true);
                }}
                onDragLeave={() => setIsDragging(false)}
                onDrop={handleDrop}
                className={`rounded-lg border-2 border-dashed p-6 text-center transition ${
                  isDragging
                    ? 'border-emerald-400 bg-emerald-500/10'
                    : 'border-slate-700 bg-[#080d1a]/80 hover:border-slate-600'
                }`}
              >
                <Upload className="mx-auto mb-2 h-6 w-6 text-sky-400" />
                <p className="text-xs font-medium text-slate-200">
                  Drag &amp; drop a Clash of Clans base screenshot (PNG, JPG, WEBP)
                </p>
                <p className="mt-1 text-[11px] text-slate-500">
                  Validated via Pillow &amp; OpenCV pixel decoding (120px–8192px, max 12 MB). Replacing replaces active canvas.
                </p>
                <input
                  ref={imageInputRef}
                  type="file"
                  aria-label="Upload Base Screenshot"
                  accept="image/png,image/jpeg,image/webp"
                  className="hidden"
                  onChange={(e) => {
                    const file = e.target.files?.[0];
                    if (file) validateAndUploadScreenshot(file);
                    e.target.value = '';
                  }}
                />
                <button
                  type="button"
                  disabled={isLabBusy}
                  onClick={() => imageInputRef.current?.click()}
                  className="mt-3 inline-flex items-center gap-2 rounded-md border border-sky-500/40 bg-sky-500/15 px-4 py-1.5 text-xs font-medium text-sky-100 hover:bg-sky-500/25 disabled:opacity-50"
                >
                  {activeImage ? 'Replace Uploaded Screenshot' : 'Choose Screenshot File'}
                </button>
              </div>

              {uploadProgress !== null && (
                <div className="space-y-1">
                  <div className="flex justify-between font-mono text-[11px] text-sky-300">
                    <span>Uploading &amp; verifying binary header...</span>
                    <span>{uploadProgress}%</span>
                  </div>
                  <div className="h-1.5 w-full overflow-hidden rounded bg-slate-800">
                    <div className="h-full bg-sky-500 transition-all" style={{ width: `${uploadProgress}%` }} />
                  </div>
                </div>
              )}

              {activeImage && (
                <div className="space-y-3 rounded-lg border border-slate-800 bg-[#080d1a] p-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <div className="text-xs font-medium text-slate-200">{activeImage.original_filename}</div>
                      <div className="font-mono text-[11px] text-slate-400">
                        {activeImage.width}x{activeImage.height}px · {(activeImage.file_size_bytes / 1024).toFixed(1)} KB · Status:{' '}
                        {activeImage.processing_status}
                      </div>
                    </div>
                    <div className="flex flex-wrap gap-2">
                      <button
                        type="button"
                        disabled={isLabBusy}
                        onClick={() => void transformScreenshot(activeImage.id, { rotate_degrees: 90 }).catch(() => {})}
                        className="inline-flex items-center gap-1 rounded border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-[11px] text-slate-200 hover:border-amber-400/60 disabled:opacity-50"
                      >
                        <RotateCw className="h-3 w-3" />
                        Rotate 90°
                      </button>
                      <button
                        type="button"
                        disabled={isLabBusy}
                        onClick={() =>
                          void transformScreenshot(activeImage.id, {
                            rotate_degrees: 0,
                            crop_x: 0.12,
                            crop_y: 0.05,
                            crop_w: 0.78,
                            crop_h: 0.85,
                          }).catch(() => {})
                        }
                        className="inline-flex items-center gap-1 rounded border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-[11px] text-slate-200 hover:border-amber-400/60 disabled:opacity-50"
                      >
                        <Crop className="h-3 w-3" />
                        Crop Playfield Center
                      </button>
                      <button
                        type="button"
                        disabled={isLabBusy}
                        onClick={() => void analyzeVisual(true).catch(() => {})}
                        className="inline-flex items-center gap-1.5 rounded-lg border-2 border-emerald-300/70 border-b-4 border-b-emerald-900 bg-gradient-to-b from-emerald-400 to-emerald-600 px-3 py-1.5 text-xs font-bold text-white shadow hover:brightness-105 disabled:opacity-50"
                      >
                        <ScanSearch className="h-3.5 w-3.5" />
                        Run Scout Analysis
                      </button>
                      <button
                        type="button"
                        onClick={() => setActiveScreen('scout-intelligence')}
                        className="inline-flex items-center gap-1.5 rounded-md border border-slate-700 bg-slate-800 px-3 py-1.5 text-xs text-slate-200 hover:border-sky-500/50"
                      >
                        Open Scout Map
                      </button>
                    </div>
                  </div>
                  {activeImage.image_url && (
                    <img
                      src={activeImage.image_url}
                      alt={activeImage.original_filename}
                      className="max-h-64 w-full rounded border border-slate-800 object-contain bg-black/50"
                    />
                  )}
                </div>
              )}
            </div>
          ) : inputMode === 'video' ? (
            <div className="space-y-4">
              <div
                onDragOver={(e) => {
                  e.preventDefault();
                  setIsDragging(true);
                }}
                onDragLeave={() => setIsDragging(false)}
                onDrop={handleDrop}
                className="rounded-lg border-2 border-dashed border-slate-700 bg-[#080d1a]/80 p-6 text-center"
              >
                <FileVideo className="mx-auto mb-2 h-6 w-6 text-amber-400" />
                <p className="text-xs font-medium text-slate-200">
                  Upload MP4 or WEBM Scout/Replay Video (Max 80 MB, 120s)
                </p>
                <p className="mt-1 text-[11px] text-slate-500">
                  OpenCV samples configurable keyframes and eliminates near-duplicate frames via perceptual dHash.
                </p>
                <input
                  ref={videoInputRef}
                  type="file"
                  aria-label="Upload Video File"
                  accept="video/mp4,video/webm"
                  className="hidden"
                  onChange={(e) => {
                    const file = e.target.files?.[0];
                    if (file) validateAndUploadVideo(file);
                    e.target.value = '';
                  }}
                />
                <button
                  type="button"
                  disabled={isLabBusy}
                  onClick={() => videoInputRef.current?.click()}
                  className="mt-3 inline-flex items-center gap-2 rounded-md border border-amber-500/40 bg-amber-500/15 px-4 py-1.5 text-xs font-medium text-amber-100 hover:bg-amber-500/25 disabled:opacity-50"
                >
                  Choose Video File
                </button>
              </div>

              {activeVideo && (
                <div className="space-y-3 rounded-lg border border-slate-800 bg-[#080d1a] p-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <div className="text-xs font-medium text-slate-200">{activeVideo.original_filename}</div>
                      <div className="font-mono text-[11px] text-slate-400">
                        {activeVideo.width}x{activeVideo.height} · Duration {activeVideo.duration_seconds ?? 0}s ·{' '}
                        {activeVideo.fps ?? 0} fps · {activeVideo.processing_status}
                      </div>
                    </div>
                  </div>
                  <div className="flex flex-wrap items-end gap-3">
                    <div>
                      <label htmlFor="vis-sample-fps" className="mb-1 block text-[11px] text-slate-400">Sample FPS</label>
                      <input
                        id="vis-sample-fps"
                        type="number"
                        step="0.5"
                        min="0.5"
                        max="5"
                        value={sampleFps}
                        onChange={(e) => setSampleFps(Number(e.target.value))}
                        className="w-24 rounded border border-slate-700 bg-slate-900 px-2 py-1 font-mono text-xs text-slate-200"
                      />
                    </div>
                    <div>
                      <label htmlFor="vis-max-frames" className="mb-1 block text-[11px] text-slate-400">Max Frames</label>
                      <input
                        id="vis-max-frames"
                        type="number"
                        min="1"
                        max="24"
                        value={maxFrames}
                        onChange={(e) => setMaxFrames(Number(e.target.value))}
                        className="w-24 rounded border border-slate-700 bg-slate-900 px-2 py-1 font-mono text-xs text-slate-200"
                      />
                    </div>
                    <button
                      type="button"
                      disabled={isLabBusy}
                      onClick={handleProcessVideo}
                      className="rounded-md border border-sky-500/40 bg-sky-500/15 px-3 py-1.5 text-xs font-medium text-sky-100 hover:bg-sky-500/25 disabled:opacity-50"
                    >
                      Extract &amp; Deduplicate Frames
                    </button>
                    {sessionDetail && sessionDetail.extracted_frames.length > 0 && (
                      <button
                        type="button"
                        disabled={isLabBusy}
                        onClick={() => void analyzeVisual(true).catch(() => {})}
                        className="rounded-md border border-emerald-500/40 bg-emerald-500/20 px-3 py-1.5 text-xs font-medium text-emerald-100 disabled:opacity-50"
                      >
                        Analyze Unique Frames
                      </button>
                    )}
                  </div>

                  {sessionDetail && sessionDetail.extracted_frames.length > 0 && (
                    <div className="grid grid-cols-3 gap-2 pt-2 sm:grid-cols-4">
                      {sessionDetail.extracted_frames.map((frame) => (
                        <div key={frame.id} className="rounded border border-slate-800 bg-slate-950 p-1.5">
                          {frame.image_url && (
                            <img
                              src={frame.image_url}
                              alt={`Frame ${frame.frame_index}`}
                              className="h-20 w-full rounded object-cover"
                            />
                          )}
                          <div className="mt-1 flex items-center justify-between font-mono text-[10px] text-slate-400">
                            <span>@{frame.timestamp_seconds}s</span>
                            <StatusBadge tone={frame.is_duplicate ? 'amber' : 'green'}>
                              {frame.is_duplicate ? 'DUP SKIP' : 'UNIQUE'}
                            </StatusBadge>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </div>
          ) : (
            <div className="space-y-3 rounded-lg border border-slate-800 bg-[#080d1a] p-5">
              <p className="text-xs text-slate-300">
                Browser Live Screen Capture runs with explicit OS permission via{' '}
                <code className="font-mono text-sky-300">navigator.mediaDevices.getDisplayMedia</code> and streams
                interval frames over WebSocket without storing unauthorized recordings.
              </p>
              <button
                type="button"
                onClick={() => setActiveScreen('live-assistant')}
                className="inline-flex items-center gap-2 rounded-md border border-emerald-500/50 bg-emerald-500/20 px-4 py-2 text-xs font-medium text-emerald-100 hover:bg-emerald-500/30"
              >
                <Radio className="h-4 w-4" />
                Open Screen 9 — Live Raid Assistant
              </button>
            </div>
          )}

          {/* Honest Scout CV Capabilities Disclosure */}
          <div className="rounded-md border border-amber-500/25 bg-amber-500/5 p-3 text-xs text-amber-200/90">
            <div className="font-semibold text-amber-300">
              Scout Computer Vision Provenance: {capabilities?.model_name ?? 'Loading...'}
            </div>
            <p className="mt-1 text-[11px] text-slate-300">
              {lastAnalyzeDisclosure ?? capabilities?.limitations[0] ?? ''}
            </p>
            {sessionDetail && sessionDetail.detections.length > 0 && (
              <div className="mt-2 flex items-center justify-between border-t border-amber-500/20 pt-2">
                <span className="inline-flex items-center gap-1.5 text-[11px] text-emerald-300">
                  <CheckCircle2 className="h-3.5 w-3.5" />
                  {sessionDetail.detections.length} detection/ROI record(s) stored in session.
                </span>
                <button
                  type="button"
                  onClick={() => setActiveScreen('scout-intelligence')}
                  className="font-mono text-[11px] text-sky-300 underline"
                >
                  Proceed to Screen 2 →
                </button>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
