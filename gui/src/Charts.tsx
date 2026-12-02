import { useState } from 'react';
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { PathColumns, StabilizeResult } from './api';

type Column = keyof PathColumns;
const COLUMN_LABELS: Record<Column, string> = {
  x: 'x (px)',
  y: 'y (px)',
  angle: 'angle (rad)',
};

export function PathChart({ path }: { path: StabilizeResult['path'] }) {
  const [column, setColumn] = useState<Column>('x');
  const rows = path.raw[column].map((rawValue, frame) => ({
    frame,
    raw: rawValue,
    smooth: path.smooth[column][frame],
  }));

  return (
    <section className="chart">
      <h2>Camera path</h2>
      <div className="tabs">
        {(Object.keys(COLUMN_LABELS) as Column[]).map((name) => (
          <button
            key={name}
            className={name === column ? 'active' : ''}
            onClick={() => setColumn(name)}
          >
            {name}
          </button>
        ))}
      </div>
      <ResponsiveContainer width="100%" height={280}>
        <LineChart data={rows}>
          <CartesianGrid strokeDasharray="3 3" />
          <XAxis
            dataKey="frame"
            label={{ value: 'frame', position: 'insideBottom', offset: -2 }}
          />
          <YAxis
            label={{
              value: COLUMN_LABELS[column],
              angle: -90,
              position: 'insideLeft',
            }}
          />
          <Tooltip />
          <Legend />
          <Line
            dataKey="raw"
            stroke="#aaaaaa"
            strokeWidth={3}
            dot={false}
            isAnimationActive={false}
          />
          <Line
            dataKey="smooth"
            stroke="#1f77b4"
            dot={false}
            isAnimationActive={false}
          />
        </LineChart>
      </ResponsiveContainer>
    </section>
  );
}

export function SpectrumChart({
  spectrum,
}: {
  spectrum: StabilizeResult['spectrum'];
}) {
  // Log scale cannot show 0, so 0 becomes "no point"
  const positiveOrNull = (value: number) => (value > 0 ? value : null);
  const rows = spectrum.frequency.map((frequency, index) => ({
    frequency,
    original: positiveOrNull(spectrum.raw[index]),
    stabilized: positiveOrNull(spectrum.stabilized[index]),
  }));

  return (
    <section className="chart">
      <h2>Spectrum of x speed</h2>
      <p className="chart-note">Shake shows up above 2 Hz. Lower is calmer.</p>
      <ResponsiveContainer width="100%" height={280}>
        <LineChart data={rows}>
          <CartesianGrid strokeDasharray="3 3" />
          <XAxis
            dataKey="frequency"
            type="number"
            domain={[0, 'dataMax']}
            label={{ value: 'Hz', position: 'insideBottom', offset: -2 }}
          />
          <YAxis
            scale="log"
            domain={['auto', 'auto']}
            allowDataOverflow
            tickFormatter={(value: number) => value.toExponential(0)}
          />
          <Tooltip />
          <Legend />
          <Line
            dataKey="original"
            stroke="#aaaaaa"
            strokeWidth={3}
            dot={false}
            isAnimationActive={false}
          />
          <Line
            dataKey="stabilized"
            stroke="#d62728"
            dot={false}
            isAnimationActive={false}
          />
        </LineChart>
      </ResponsiveContainer>
    </section>
  );
}
