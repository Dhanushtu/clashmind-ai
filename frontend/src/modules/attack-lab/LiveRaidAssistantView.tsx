import { AlertTriangle, Monitor, MonitorOff, Radio } from 'lucide-react';
import { useCallback, useEffect, useRef, useState } from 'react';
import { StatusBadge } from '../../components/ui/StatusBadge';
import type { LiveCalloutEventItem } from '../../types/warRoom';
import { useVisualLab } from './VisualLabContext';
import { VisualLabHeader } from './VisualLabHeader';

export function LiveRaidAssistantView() {
  const {
    activeSessionId,
    sessionDetail,
    selectedStrategyId,
    setSelectedStrategyId,
    appendLiveCallout,
  } = useVisualLab();

  const [wsState, setWsState] = useState<'disconnected' | 'connecting' | 'streaming' | 'error'>('disconnected');
  const [isSharing, setIsSharing] = useState(false);
  const [captureError, setCaptureError] = useState<string | null>(null);
  const [intervalMs, setIntervalMs] = useState(1500);
  const [lastLatencyMs, setLastLatencyMs] = useState<number | null>(null);
  const [lastFrameTime, setLastFrameTime] = useState<string | null>(null);

  const videoRef = useRef<HTMLVideoElement | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const wsRef = useRef<WebSocket | null>(null);
  const timerRef = useRef<number | null>(null);
  const isSharingRef = useRef(false);

  const strategies = sessionDetail?.strategies ?? [];
  const activeStratId = selectedStrategyId ?? strategies[0]?.id ?? null;

  const stopSharing = useCallback(() => {
    isSharingRef.current = false;
    if (timerRef.current !== null) {
      window.clearInterval(timerRef.current);
      timerRef.current = null;
    }
    if (wsRef.current) {
      try {
        if (wsRef.current.readyState === WebSocket.OPEN) {
          wsRef.current.send(JSON.stringify({ type: 'stop' }));
        }
        wsRef.current.close();
      } catch {
        // Ignore teardown socket close noise
      }
      wsRef.current = null;
    }
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
    if (videoRef.current) {
      videoRef.current.srcObject = null;
    }
    setIsSharing(false);
    setWsState('disconnected');
  }, []);

  useEffect(() => {
    return () => stopSharing();
  }, [stopSharing]);

  async function startSharing() {
    setCaptureError(null);
    if (!activeSessionId) {
      setCaptureError('Select or create a Visual Session on Screen 1 first.');
      return;
    }
    if (!navigator.mediaDevices || typeof navigator.mediaDevices.getDisplayMedia !== 'function') {
      setCaptureError(
        'Browser Screen Capture API (navigator.mediaDevices.getDisplayMedia) is unavailable in this environment.'
      );
      return;
    }

    let mediaStream: MediaStream;
    try {
      mediaStream = await navigator.mediaDevices.getDisplayMedia({
        video: { frameRate: { ideal: 5, max: 15 } },
        audio: false,
      });
    } catch (err) {
      const msg =
        err instanceof Error
          ? `Screen-sharing permission denied or cancelled: ${err.message}`
          : 'Screen-sharing permission was denied or cancelled.';
      setCaptureError(msg);
      return;
    }

    streamRef.current = mediaStream;
    if (videoRef.current) {
      videoRef.current.srcObject = mediaStream;
    }

    const [videoTrack] = mediaStream.getVideoTracks();
    if (videoTrack) {
      videoTrack.onended = () => {
        stopSharing();
      };
    }

    setWsState('connecting');
    const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const wsUrl = `${proto}//${window.location.host}/api/v1/visual-lab/sessions/${activeSessionId}/live`;
    const ws = new WebSocket(wsUrl);
    wsRef.current = ws;

    ws.onopen = () => {
      isSharingRef.current = true;
      setWsState('streaming');
      setIsSharing(true);
      if (activeStratId) {
        ws.send(JSON.stringify({ type: 'select_strategy', strategy_id: activeStratId }));
      }

      timerRef.current = window.setInterval(() => {
        const video = videoRef.current;
        const canvas = canvasRef.current;
        if (!video || !canvas || !wsRef.current || wsRef.current.readyState !== WebSocket.OPEN) {
          return;
        }
        if (video.videoWidth < 120 || video.videoHeight < 120) return;

        canvas.width = Math.min(960, video.videoWidth);
        canvas.height = Math.round((canvas.width / video.videoWidth) * video.videoHeight);
        const ctx = canvas.getContext('2d');
        if (!ctx) return;
        ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
        canvas.toBlob(
          (blob) => {
            if (!blob || !wsRef.current || wsRef.current.readyState !== WebSocket.OPEN) return;
            void blob.arrayBuffer().then((buf) => {
              if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
                wsRef.current.send(buf);
              }
            });
          },
          'image/jpeg',
          0.75
        );
      }, intervalMs);
    };

    ws.onmessage = (event) => {
      try {
        const msg = JSON.parse(String(event.data));
        if (msg.type === 'callout' && msg.callout) {
          const ev: LiveCalloutEventItem = msg.callout;
          appendLiveCallout(ev);
          setLastLatencyMs(ev.frame_metrics.processing_ms ?? null);
          setLastFrameTime(new Date(ev.created_at).toLocaleTimeString());
        } else if (msg.type === 'frame_error' || msg.type === 'error') {
          setCaptureError(msg.message ?? 'WebSocket live processing reported an error.');
        }
      } catch {
        // Ignore malformed server heartbeat
      }
    };

    ws.onerror = () => {
      setWsState('error');
      setCaptureError('WebSocket connection lost during screen share. Stopped capture safely.');
      stopSharing();
    };

    ws.onclose = () => {
      if (isSharingRef.current) {
        setCaptureError('WebSocket connection closed unexpectedly. Stopped live screen sharing safely.');
        stopSharing();
      }
    };
  }

  const callouts = sessionDetail?.live_callouts ?? [];
  const latestCallout = callouts[0] ?? null;

  return (
    <div className="space-y-6">
      <VisualLabHeader subtitle="Screen 9 // Advisory Live Raid Callouts streamed cleanly from explicit browser screen-share frames over WebSocket. Human stays in control; hidden traps & troop HP are never fabricated." />

      {!activeSessionId ? (
        <div className="rounded-lg border border-slate-800 bg-[#0b1222] p-8 text-center text-xs text-slate-400">
          Select or create a Visual Session first.
        </div>
      ) : (
        <div className="space-y-4">
          {captureError && (
            <div className="flex items-start gap-2 rounded-md border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-xs text-rose-200">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{captureError}</span>
            </div>
          )}

          {/* Controls */}
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-800 bg-[#0b1222]/90 p-4">
            <div className="flex flex-wrap items-center gap-3">
              <StatusBadge tone={wsState === 'streaming' ? 'green' : wsState === 'error' ? 'red' : 'slate'}>
                <Radio className="h-3 w-3" />
                WebSocket: {wsState}
              </StatusBadge>
              <select
                aria-label="Live Strategy Guide"
                value={activeStratId ?? ''}
                onChange={(e) => setSelectedStrategyId(e.target.value ? Number(e.target.value) : null)}
                className="rounded border border-slate-700 bg-[#080d1a] px-2.5 py-1.5 text-xs text-slate-100"
              >
                <option value="">-- No active strategy --</option>
                {strategies.map((s) => (
                  <option key={s.id} value={s.id}>
                    Guide: {s.name}
                  </option>
                ))}
              </select>
              <label className="flex items-center gap-1.5 font-mono text-[11px] text-slate-400">
                Sample Interval (ms):
                <input
                  type="number"
                  min={500}
                  max={5000}
                  step={500}
                  disabled={isSharing}
                  value={intervalMs}
                  onChange={(e) => setIntervalMs(Number(e.target.value))}
                  className="w-20 rounded border border-slate-700 bg-[#080d1a] px-2 py-1 text-xs text-slate-200"
                />
              </label>
            </div>

            <div className="flex gap-2">
              {!isSharing ? (
                <button
                  type="button"
                  onClick={() => void startSharing()}
                  className="inline-flex items-center gap-2 rounded-lg border-2 border-emerald-300/70 border-b-4 border-b-emerald-900 bg-gradient-to-b from-emerald-400 to-emerald-600 px-4 py-1.5 font-game-display text-xs font-bold tracking-wider text-white uppercase shadow hover:brightness-105"
                >
                  <Monitor className="h-4 w-4" />
                  Start Screen Sharing
                </button>
              ) : (
                <button
                  type="button"
                  onClick={stopSharing}
                  className="inline-flex items-center gap-2 rounded-lg border-2 border-rose-300/70 border-b-4 border-b-rose-900 bg-gradient-to-b from-rose-500 to-rose-700 px-4 py-1.5 font-game-display text-xs font-bold tracking-wider text-white uppercase shadow hover:brightness-105"
                >
                  <MonitorOff className="h-4 w-4" />
                  Stop Screen Sharing
                </button>
              )}
            </div>
          </div>

          <div className="grid gap-6 lg:grid-cols-12">
            {/* Video Preview + Telemetry */}
            <div className="game-panel-forest space-y-3 p-4 lg:col-span-6">
              <div className="flex items-center justify-between text-xs text-slate-400">
                <span>Live Shared Screen Preview</span>
                <span className="font-mono text-[11px]">
                  Latency: {lastLatencyMs !== null ? `${lastLatencyMs} ms` : 'N/A'} · Last Frame:{' '}
                  {lastFrameTime ?? 'Never'}
                </span>
              </div>
              <div className="relative flex aspect-video items-center justify-center overflow-hidden rounded border border-slate-800 bg-black">
                <video
                  ref={videoRef}
                  autoPlay
                  playsInline
                  muted
                  className={`h-full w-full object-contain ${isSharing ? 'block' : 'hidden'}`}
                />
                {!isSharing && (
                  <p className="px-6 text-center text-xs text-slate-500">
                    Screen sharing is OFF. No frames are being captured in the background. Click &ldquo;Start Screen Sharing&rdquo; to select a window.
                  </p>
                )}
              </div>
              <canvas ref={canvasRef} className="hidden" />
              <div className="rounded border border-amber-500/30 bg-amber-500/5 p-3 text-[11px] text-amber-200/90">
                Advisory Only: Live stream uses OpenCV frame transition &amp; quality telemetry paired with your selected tactical plan. It does NOT claim live troop health tracking, spell timer detection, or hidden trap activation.
              </div>
            </div>

            {/* Latest Callout & History */}
            <div className="game-panel-stone space-y-3 p-4 lg:col-span-6">
              <h3 className="font-game-display text-xs font-bold tracking-wider text-amber-200 uppercase">
                Latest Advisory Callout
              </h3>
              {latestCallout ? (
                <div
                  className={`rounded-lg border p-4 text-xs ${
                    latestCallout.is_uncertain
                      ? 'border-amber-500/40 bg-amber-500/10 text-amber-100'
                      : 'border-emerald-500/40 bg-emerald-500/10 text-emerald-100'
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <StatusBadge tone={latestCallout.is_uncertain ? 'amber' : 'green'}>
                      {latestCallout.related_stage}
                    </StatusBadge>
                    <span className="font-mono text-[10px]">
                      Conf {Math.round(latestCallout.confidence * 100)}% · {latestCallout.processing_mode}
                    </span>
                  </div>
                  <p className="mt-2 text-sm font-medium">{latestCallout.callout_text}</p>
                  <p className="mt-1 font-mono text-[10px] opacity-80">
                    Evidence: {latestCallout.evidence_source}
                  </p>
                </div>
              ) : (
                <div className="rounded border border-dashed border-slate-700 p-6 text-center text-xs text-slate-500">
                  No live callouts emitted yet.
                </div>
              )}

              <h3 className="pt-2 text-xs font-semibold text-slate-400 uppercase">
                Callout Event History ({callouts.length})
              </h3>
              <div className="max-h-60 space-y-1.5 overflow-y-auto">
                {callouts.map((ev) => (
                  <div key={ev.id} className="rounded border border-slate-800 bg-[#080d1a] p-2.5 text-xs">
                    <div className="flex items-center justify-between font-mono text-[10px] text-slate-400">
                      <span>{ev.related_stage}</span>
                      <span>
                        {new Date(ev.created_at).toLocaleTimeString()} · {ev.frame_metrics.processing_ms ?? '?'}ms
                      </span>
                    </div>
                    <p className="mt-1 text-slate-200">{ev.callout_text}</p>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
