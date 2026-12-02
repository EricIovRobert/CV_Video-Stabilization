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

export interface StabilizeResult {
  comparison_url: string;
  fps: number;
  path: { raw: PathColumns; smooth: PathColumns };
  spectrum: { frequency: number[]; raw: number[]; stabilized: number[] };
  metrics: {
    raw: VideoScore;
    stabilized: VideoScore;
    zoom_used: number;
    zoom_needed: number;
    crop_kept: number;
    borders_show: boolean;
  };
}

async function readJson<T>(response: Response): Promise<T> {
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(body.detail ?? `request failed (${response.status})`);
  }
  return response.json();
}

export async function fetchClips(): Promise<Clip[]> {
  return readJson(await fetch('/api/clips'));
}

export async function fetchFilters(): Promise<FilterSpecs> {
  return readJson(await fetch('/api/filters'));
}

export async function runStabilize(
  clip: string,
  filter: string,
  parameters: Record<string, number>,
): Promise<StabilizeResult> {
  const response = await fetch('/api/stabilize', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ clip, filter, parameters }),
  });
  return readJson(response);
}
