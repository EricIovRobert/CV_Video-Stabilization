import { StabilizeResult } from './api';

export default function MetricsTable({
  metrics,
}: {
  metrics: StabilizeResult['metrics'];
}) {
  return (
    <table className="metrics">
      <thead>
        <tr>
          <th></th>
          <th>Original</th>
          <th>Stabilized</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <td>Shake above 2 Hz (px, lower is better)</td>
          <td>{metrics.raw.shake_rms_px.toFixed(2)}</td>
          <td>{metrics.stabilized.shake_rms_px.toFixed(2)}</td>
        </tr>
        <tr>
          <td>Stability score (0-1, higher is better)</td>
          <td>{metrics.raw.stability_score.toFixed(3)}</td>
          <td>{metrics.stabilized.stability_score.toFixed(3)}</td>
        </tr>
        <tr>
          <td>Zoom needed / used</td>
          <td colSpan={2}>
            {metrics.zoom_needed.toFixed(2)} / {metrics.zoom_used.toFixed(2)}
            {metrics.borders_show && (
              <span className="warning">
                {' '}
                (above the 1.3 cap: borders show)
              </span>
            )}
          </td>
        </tr>
        <tr>
          <td>Part of frame kept</td>
          <td colSpan={2}>{(metrics.crop_kept * 100).toFixed(0)}%</td>
        </tr>
      </tbody>
    </table>
  );
}
