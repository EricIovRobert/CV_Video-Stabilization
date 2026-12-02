// Types and calls for the Python backend (server.py)

export interface Clip {
  name: string;
  width: number;
  height: number;
  fps: number;
  frames: number;
}

export interface ParameterSpec {
  name: string;
  default: number;
  min: number;
  max: number;
  step: number;
  unit: string;
}

export type FilterSpecs = Record<string, ParameterSpec[]>;

export interface PathColumns {
  x: number[];
  y: number[];
  angle: number[];
}

export interface VideoScore {
  stability_score: number;
  shake_rms_px: number;
  distortion: number;
}

// One stabilize run, as saved by the backend
export interface RunSummary {
  clip: string;
  filter: string;
  parameters: Record<string, number>;
  created: string;
  stabilized_url: string;
  comparison_url: string;
  metrics: {
    raw: VideoScore;
    stabilized: VideoScore;
    zoom_used: number;
    zoom_needed: number;
    crop_kept: number;
    borders_show: boolean;
  };
}

export interface StabilizeResult extends RunSummary {
  fps: number;
  path: { raw: PathColumns; smooth: PathColumns };
  spectrum: { frequency: number[]; raw: number[]; stabilized: number[] };
}

export interface ShakeResult {
  clip: string;
  comparison_url: string;
  shaken_url: string;
  error_xy_px: number;
  frame_error_xy_px: number;
  error_angle_deg: number;
  shake: PathColumns;
  recovered: PathColumns;
}

async function readJson<T>(response: Response): Promise<T> {
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(body.detail ?? `request failed (${response.status})`);
  }
  return response.json();
}

function postJson(url: string, body: object): Promise<Response> {
  return fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
}

export async function fetchClips(): Promise<Clip[]> {
  return readJson(await fetch('/api/clips'));
}

export async function fetchFilters(): Promise<FilterSpecs> {
  return readJson(await fetch('/api/filters'));
}

export async function fetchResults(clip: string): Promise<RunSummary[]> {
  return readJson(await fetch(`/api/results?clip=${encodeURIComponent(clip)}`));
}

export async function uploadClip(file: File): Promise<{ name: string }> {
  const response = await fetch(
    `/api/upload?name=${encodeURIComponent(file.name)}`,
    {
      method: 'POST',
      body: file,
    },
  );
  return readJson(response);
}

export async function runStabilize(
  clip: string,
  filter: string,
  parameters: Record<string, number>,
): Promise<StabilizeResult> {
  return readJson(
    await postJson('/api/stabilize', { clip, filter, parameters }),
  );
}

export async function addShake(
  clip: string,
  ampPx: number,
  maxRotDeg: number,
  seed: number,
): Promise<ShakeResult> {
  return readJson(
    await postJson('/api/shake', {
      clip,
      amp_px: ampPx,
      max_rot_deg: maxRotDeg,
      seed,
    }),
  );
}

export interface ComparedVideo {
  clip: string;
  fps: number;
  width: number;
  height: number;
  frames: number;
  metrics: VideoScore & { shake_percent_width: number };
  path: {
    seconds: number[];
    x_percent: number[];
    y_percent: number[];
    angle: number[];
  };
  spectrum: { frequency: number[]; power: number[] };
}

export interface CompareResult {
  comparison_url: string;
  a: ComparedVideo;
  b: ComparedVideo;
}

export async function compareClips(
  clipA: string,
  clipB: string,
): Promise<CompareResult> {
  return readJson(
    await postJson('/api/compare', { clip_a: clipA, clip_b: clipB }),
  );
}
