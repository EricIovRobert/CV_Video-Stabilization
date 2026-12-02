import { useEffect, useState } from 'react';
import { Loader2 } from 'lucide-react';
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
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Clip, ComparedVideo, CompareResult, compareClips } from './api';
import { BeforeAfterVideo, ChartSwitch, ClipPicker, ErrorText } from './shared';

const COLOR_A = '#2563eb';
const COLOR_B = '#ea580c';

type ChartChoice = 'x' | 'y' | 'angle' | 'frequency';
const CHART_OPTIONS: { value: ChartChoice; label: string }[] = [
  { value: 'x', label: 'Left-right' },
  { value: 'y', label: 'Up-down' },
  { value: 'angle', label: 'Rotation' },
  { value: 'frequency', label: 'Frequency' },
];

interface CompareTabProps {
  clips: Clip[];
  onUploaded: (clipName: string) => void;
}

export default function CompareTab(props: CompareTabProps) {
  const [clipA, setClipA] = useState('');
  const [clipB, setClipB] = useState('');
  const [isComparing, setIsComparing] = useState(false);
  const [errorMessage, setErrorMessage] = useState('');
  const [result, setResult] = useState<CompareResult | null>(null);
  const [chart, setChart] = useState<ChartChoice>('x');

  useEffect(() => {
    if (!clipA && props.clips.length > 0) setClipA(props.clips[0].name);
    if (!clipB && props.clips.length > 1) setClipB(props.clips[1].name);
  }, [props.clips]);

  async function compare() {
    setIsComparing(true);
    setErrorMessage('');
    try {
      setResult(await compareClips(clipA, clipB));
    } catch (error) {
      setErrorMessage((error as Error).message);
    } finally {
      setIsComparing(false);
    }
  }

  return (
    <div className="grid gap-6 lg:grid-cols-[280px_1fr]">
      <Card className="lg:self-start">
        <CardHeader>
          <CardTitle>Videos</CardTitle>
        </CardHeader>
        <CardContent className="flex flex-col gap-5">
          {[
            { label: 'Video A', value: clipA, setValue: setClipA },
            { label: 'Video B', value: clipB, setValue: setClipB },
          ].map((side) => (
            <div key={side.label} className="flex flex-col gap-1">
              <p className="text-sm font-semibold">{side.label}</p>
              <ClipPicker
                clips={props.clips}
                value={side.value}
                onChange={side.setValue}
                onUploaded={(name) => {
                  props.onUploaded(name);
                  side.setValue(name);
                }}
              />
            </div>
          ))}
          <Button onClick={compare} disabled={isComparing || !clipA || !clipB}>
            {isComparing && <Loader2 className="animate-spin" />}
            {isComparing ? 'Comparing...' : 'Compare'}
          </Button>
          {errorMessage && <ErrorText message={errorMessage} />}
        </CardContent>
      </Card>

      <div className="flex min-w-0 flex-col gap-6">
        <Card>
          <CardHeader>
            <CardTitle>A and B side by side</CardTitle>
          </CardHeader>
          <CardContent className="flex flex-col gap-4">
            <BeforeAfterVideo
              url={result?.comparison_url}
              version={result ? `${result.a.clip}-${result.b.clip}` : ''}
              placeholder={
                isComparing
                  ? 'Measuring both videos, this can take up to a minute.'
                  : 'Choose two videos and press Compare.'
              }
            />
            {result && <NumbersTable a={result.a} b={result.b} />}
          </CardContent>
        </Card>

        {result && (
          <Card>
            <CardHeader>
              <CardTitle>Charts</CardTitle>
            </CardHeader>
            <CardContent className="flex flex-col gap-4">
              <ChartSwitch
                options={CHART_OPTIONS}
                value={chart}
                onChange={setChart}
              />
              <CompareChart a={result.a} b={result.b} chart={chart} />
            </CardContent>
          </Card>
        )}
      </div>
    </div>
  );
}

function NumbersTable({ a, b }: { a: ComparedVideo; b: ComparedVideo }) {
  const rows = [
    {
      label: 'Size',
      explanation: '',
      value: (video: ComparedVideo) =>
        `${video.width}x${video.height}, ${video.fps} fps, ${video.frames} frames`,
    },
    {
      label: 'Shake above 2 Hz',
      explanation: 'Size of the fast wobble. Lower is better.',
      value: (video: ComparedVideo) =>
        `${video.metrics.shake_percent_width.toFixed(2)}% of width (${video.metrics.shake_rms_px.toFixed(1)} px)`,
    },
    {
      label: 'Stability score',
      explanation: 'Share of camera motion slower than 2 Hz. Higher is better.',
      value: (video: ComparedVideo) => video.metrics.stability_score.toFixed(3),
    },
  ];
  return (
    <table className="w-full text-sm">
      <thead className="text-left">
        <tr className="border-b">
          <th className="py-2 pr-4 font-normal"></th>
          <th className="py-2 pr-4 font-semibold" style={{ color: COLOR_A }}>
            A: {a.clip}
          </th>
          <th className="py-2 font-semibold" style={{ color: COLOR_B }}>
            B: {b.clip}
          </th>
        </tr>
      </thead>
      <tbody>
        {rows.map((row) => (
          <tr key={row.label} className="border-b last:border-0">
            <td className="py-2 pr-4">
              <span className="block">{row.label}</span>
              {row.explanation && (
                <span className="text-muted-foreground text-xs">
                  {row.explanation}
                </span>
              )}
            </td>
            <td className="py-2 pr-4 tabular-nums">{row.value(a)}</td>
            <td className="py-2 tabular-nums">{row.value(b)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

// A and B can have different fps, so each line has its own x values
function CompareChart({
  a,
  b,
  chart,
}: {
  a: ComparedVideo;
  b: ComparedVideo;
  chart: ChartChoice;
}) {
  function series(video: ComparedVideo) {
    if (chart === 'frequency') {
      return video.spectrum.frequency.map((x, index) => ({
        x,
        y: video.spectrum.power[index] > 0 ? video.spectrum.power[index] : null,
      }));
    }
    const values =
      chart === 'x'
        ? video.path.x_percent
        : chart === 'y'
          ? video.path.y_percent
          : video.path.angle;
    return video.path.seconds.map((x, index) => ({ x, y: values[index] }));
  }
  const isFrequency = chart === 'frequency';
  const yUnit = chart === 'angle' ? ' rad' : isFrequency ? '' : '%';

  return (
    <>
      <p className="text-muted-foreground text-sm">
        {isFrequency
          ? 'How much left-right motion each video has at each frequency. Above 2 Hz counts as shake.'
          : `Camera path over time${chart === 'angle' ? '' : ', as % of frame width'}. A smoother line means a steadier camera.`}
      </p>
      <ResponsiveContainer width="100%" height={280}>
        <LineChart margin={{ top: 4, right: 8, bottom: 4, left: 0 }}>
          <CartesianGrid stroke="#e5e5e5" vertical={false} />
          <XAxis
            dataKey="x"
            type="number"
            domain={['dataMin', 'dataMax']}
            allowDuplicatedCategory={false}
            tick={{ fontSize: 12 }}
            unit={isFrequency ? ' Hz' : ' s'}
          />
          <YAxis
            tick={{ fontSize: 12 }}
            width={64}
            unit={isFrequency ? undefined : yUnit}
            scale={isFrequency ? 'log' : 'auto'}
            domain={['auto', 'auto']}
            allowDataOverflow={isFrequency}
            tickFormatter={
              isFrequency
                ? (value: number) => value.toExponential(0)
                : undefined
            }
          />
          <Tooltip />
          <Legend />
          <Line
            data={series(a)}
            dataKey="y"
            name={`A: ${a.clip}`}
            stroke={COLOR_A}
            strokeWidth={2}
            dot={false}
            isAnimationActive={false}
          />
          <Line
            data={series(b)}
            dataKey="y"
            name={`B: ${b.clip}`}
            stroke={COLOR_B}
            strokeWidth={2}
            dot={false}
            isAnimationActive={false}
          />
        </LineChart>
      </ResponsiveContainer>
    </>
  );
}
