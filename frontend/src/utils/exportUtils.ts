/**
 * Safe CSV/JSON/WebM export utilities with OWASP CSV formula-injection protection.
 */

import type {
  AttackBlueprintData,
  ProgressionPlanSnapshot,
  VillageProfile,
  VillageUpgradeItem,
} from '../types/warRoom';

const FORMULA_PREFIX_RE = /^[=+\-@\t\r]/;

/**
 * Neutralize spreadsheet formula injection and wrap CSV cells per RFC 4180.
 */
export function sanitizeCsvCell(value: unknown): string {
  if (value === null || value === undefined) {
    return '""';
  }
  let raw = String(value);
  if (FORMULA_PREFIX_RE.test(raw)) {
    raw = `'${raw}`;
  }
  const escaped = raw.replace(/"/g, '""');
  return `"${escaped}"`;
}

/**
 * Convert tabular headers and rows into a formula-safe UTF-8 CSV document.
 */
export function buildCsvDocument(headers: readonly string[], rows: ReadonlyArray<ReadonlyArray<unknown>>): string {
  const headerLine = headers.map((h) => sanitizeCsvCell(h)).join(',');
  const dataLines = rows.map((row) => row.map((cell) => sanitizeCsvCell(cell)).join(','));
  return [headerLine, ...dataLines].join('\r\n');
}

/**
 * Serialize a Module 3 Village Upgrade & Progression Plan into safe CSV format.
 */
export function serializeUpgradePlanToCsv(
  profile: VillageProfile,
  plan: ProgressionPlanSnapshot,
  upgrades: ReadonlyArray<VillageUpgradeItem>
): string {
  const headers = [
    'Section',
    'Player',
    'TownHall',
    'SlotOrPriority',
    'ItemName',
    'StatusOrAction',
    'StartHour',
    'EndHour',
    'ResourceType',
    'Cost',
    'Notes',
  ];

  const rows: Array<Array<unknown>> = [];

  for (const alloc of plan.builder_schedule) {
    if (alloc.current_task) {
      rows.push([
        'ActiveBuilder',
        profile.player_name,
        profile.town_hall,
        `Builder #${alloc.builder_slot}`,
        alloc.current_task,
        'in_progress',
        0,
        alloc.current_remaining_hours ?? 'provisional',
        '',
        '',
        alloc.note,
      ]);
    }
    for (const item of alloc.assigned_upgrades) {
      rows.push([
        'BuilderQueue',
        profile.player_name,
        profile.town_hall,
        `Builder #${alloc.builder_slot}`,
        item.name,
        item.priority,
        item.start_hour,
        item.end_hour ?? 'provisional',
        '',
        '',
        item.duration_hours !== null ? `${item.duration_hours}h` : 'timer omitted',
      ]);
    }
  }

  for (const lab of plan.lab_recommendations) {
    rows.push([
      'Laboratory',
      profile.player_name,
      profile.town_hall,
      lab.priority,
      lab.upgrade_name,
      lab.status,
      '',
      '',
      '',
      '',
      lab.rationale,
    ]);
  }

  for (const hero of plan.hero_recommendations) {
    rows.push([
      'HeroWarCheck',
      profile.player_name,
      profile.town_hall,
      hero.war_conflict_risk,
      hero.hero_name,
      hero.action,
      '',
      '',
      '',
      '',
      hero.rationale,
    ]);
  }

  for (const upg of upgrades) {
    rows.push([
      'UpgradeItem',
      profile.player_name,
      profile.town_hall,
      upg.priority,
      upg.name,
      upg.status,
      '',
      '',
      upg.resource_type,
      upg.resource_cost ?? 'omitted',
      upg.notes ?? '',
    ]);
  }

  return buildCsvDocument(headers, rows);
}

/**
 * Trigger a browser download for a binary Blob object and revoke temporary URLs safely.
 */
export function downloadBlobFile(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement('a');
  anchor.href = url;
  anchor.download = filename;
  anchor.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

/**
 * Trigger a UTF-8 text/JSON/CSV browser download cleanly.
 */
export function downloadTextFile(content: string, filename: string, mimeType: string): void {
  const blob = new Blob([content], { type: `${mimeType};charset=utf-8` });
  downloadBlobFile(blob, filename);
}

/**
 * Render an animated annotated `.webm` tactical raid clip from blueprint layers via HTML5 Canvas + MediaRecorder.
 */
export async function exportAnnotatedBlueprintWebm(
  blueprint: AttackBlueprintData,
  backgroundUrl: string | null
): Promise<{ exported: boolean; message: string }> {
  if (typeof window === 'undefined' || typeof MediaRecorder === 'undefined') {
    return {
      exported: false,
      message: 'WebM MediaRecorder is unavailable in this browser/headless environment.',
    };
  }
  const mime = ['video/webm;codecs=vp9', 'video/webm;codecs=vp8', 'video/webm'].find((m) =>
    MediaRecorder.isTypeSupported(m)
  );
  if (!mime) {
    return { exported: false, message: 'No supported video/webm MediaRecorder codec found.' };
  }

  const canvas = document.createElement('canvas');
  canvas.width = 960;
  canvas.height = 540;
  const ctx = canvas.getContext('2d');
  if (!ctx || typeof canvas.captureStream !== 'function') {
    return { exported: false, message: 'Canvas 2D stream capture is unavailable in this environment.' };
  }

  let bgImage: HTMLImageElement | null = null;
  if (backgroundUrl) {
    bgImage = await new Promise<HTMLImageElement | null>((resolve) => {
      const img = new Image();
      img.crossOrigin = 'anonymous';
      img.onload = () => resolve(img);
      img.onerror = () => resolve(null);
      img.src = backgroundUrl;
    });
  }

  const stream = canvas.captureStream(20);
  const chunks: BlobPart[] = [];
  const recorder = new MediaRecorder(stream, { mimeType: mime });
  recorder.ondataavailable = (ev) => {
    if (ev.data.size > 0) chunks.push(ev.data);
  };

  const stopped = new Promise<Blob>((resolve) => {
    recorder.onstop = () => resolve(new Blob(chunks, { type: 'video/webm' }));
  });

  recorder.start(100);
  const totalFrames = 36;
  const route = blueprint.layers.main_route ?? [];

  for (let f = 0; f < totalFrames; f++) {
    ctx.fillStyle = '#09130d';
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    if (bgImage) {
      ctx.drawImage(bgImage, 0, 0, canvas.width, canvas.height);
      ctx.fillStyle = 'rgba(0,0,0,0.22)';
      ctx.fillRect(0, 0, canvas.width, canvas.height);
    }

    // Draw buildings
    for (const b of blueprint.layers.buildings ?? []) {
      ctx.strokeStyle = b.verification_status === 'confirmed' ? '#10b981' : '#f59e0b';
      ctx.lineWidth = 2;
      ctx.strokeRect(
        b.bbox.x * canvas.width,
        b.bbox.y * canvas.height,
        b.bbox.w * canvas.width,
        b.bbox.h * canvas.height
      );
    }

    // Animate route progression
    if (route.length >= 2) {
      const activeCount = Math.max(2, Math.ceil(((f + 1) / totalFrames) * route.length));
      ctx.beginPath();
      ctx.strokeStyle = '#34d399';
      ctx.lineWidth = 4;
      for (let i = 0; i < Math.min(activeCount, route.length); i++) {
        const px = route[i].x * canvas.width;
        const py = route[i].y * canvas.height;
        if (i === 0) ctx.moveTo(px, py);
        else ctx.lineTo(px, py);
      }
      ctx.stroke();
    }

    // HUD Caption
    ctx.fillStyle = 'rgba(10, 20, 15, 0.82)';
    ctx.fillRect(16, 16, 460, 42);
    ctx.fillStyle = '#fde68a';
    ctx.font = 'bold 15px sans-serif';
    ctx.fillText(`ClashMind Blueprint: ${blueprint.layers.strategy_name}`, 28, 42);

    await new Promise((r) => setTimeout(r, 45));
  }

  recorder.stop();
  const blob = await stopped;
  downloadBlobFile(blob, `clashmind-blueprint-s${blueprint.session_id}-v${blueprint.blueprint_version}.webm`);
  return { exported: true, message: 'Exported animated annotated .webm tactical clip.' };
}
