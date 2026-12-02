import { useEffect, useState } from 'react';
import { Loader2 } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Clip, PathColumns, ShakeResult, addShake } from './api';
import {
  BeforeAfterVideo,
  ChartSwitch,
  ClipPicker,
  DownloadLink,
  ErrorText,
  NumberField,
  Stat,
  TwoLineChart,
} from './shared';

type ChartChoice = keyof PathColumns;
const CHART_OPTIONS: { value: ChartChoice; label: string }[] = [
  { value: 'x', label: 'Left-right' },
  { value: 'y', label: 'Up-down' },
  { value: 'angle', label: 'Rotation' },
];

interface ShakeTabProps {
  clips: Clip[];
  onClipAdded: (clipName: string) => void;
}

export default function ShakeTab(props: ShakeTabProps) {
  const [clipName, setClipName] = useState('');
  // Limits match SHAKE_LIMITS in server.py
  const [ampPx, setAmpPx] = useState(4);
  const [maxRotDeg, setMaxRotDeg] = useState(1.5);
  const [seed, setSeed] = useState(0);
  const [isShaking, setIsShaking] = useState(false);
  const [errorMessage, setErrorMessage] = useState('');
  const [result, setResult] = useState<ShakeResult | null>(null);
  const [chart, setChart] = useState<ChartChoice>('x');

  useEffect(() => {
    if (!clipName && props.clips.length > 0) setClipName(props.clips[0].name);
  }, [props.clips]);

  async function shake() {
    setIsShaking(true);
    setErrorMessage('');
    try {
      const shakeOutcome = await addShake(clipName, ampPx, maxRotDeg, seed);
      setResult(shakeOutcome);
      props.onClipAdded(shakeOutcome.clip); // the shaken clip can now be picked in the Stabilize tab
    } catch (error) {
      setErrorMessage((error as Error).message);
    } finally {
      setIsShaking(false);
    }
  }

  return (
    <div className="grid gap-6 lg:grid-cols-[280px_1fr]">
      <Card className="lg:self-start">
        <CardHeader>
          <CardTitle>Settings</CardTitle>
        </CardHeader>
        <CardContent className="flex flex-col gap-5">
          <ClipPicker
            clips={props.clips}
            value={clipName}
            onChange={setClipName}
            onUploaded={(name) => {
              props.onClipAdded(name);
              setClipName(name);
            }}
          />
          <NumberField
            id="shake-size"
            label="Shake size (px)"
            value={ampPx}
            min={0.5}
            max={50}
            step={0.5}
            onChange={setAmpPx}
          />
          <NumberField
            id="shake-rotation"
            label="Rotation (degrees)"
            value={maxRotDeg}
            min={0}
            max={10}
            step={0.5}
            onChange={setMaxRotDeg}
          />
          <NumberField
            id="shake-seed"
            label="Seed"
            value={seed}
            min={0}
            max={9999}
            step={1}
            onChange={setSeed}
          />
          <Button onClick={shake} disabled={isShaking || !clipName}>
            {isShaking && <Loader2 className="animate-spin" />}
            {isShaking ? 'Adding shake...' : 'Add shake'}
          </Button>
          {errorMessage && <ErrorText message={errorMessage} />}
        </CardContent>
      </Card>

      <div className="flex min-w-0 flex-col gap-6">
        <Card>
          <CardHeader>
            <CardTitle>Original and shaken</CardTitle>
          </CardHeader>
          <CardContent className="flex flex-col gap-4">
            <BeforeAfterVideo
              url={result?.comparison_url}
              version={result?.clip ?? ''}
              placeholder={
                isShaking
                  ? 'Adding shake, this can take up to a minute.'
                  : 'Choose a clip and press Add shake.'
              }
            />
            {result && (
              <>
                <div className="grid gap-4 sm:grid-cols-3">
                  <Stat
                    label="Shake added"
                    value={`${ampPx} px, ${maxRotDeg}°`}
                    note="Largest value"
                  />
                  <Stat
                    label="Tracker error per frame"
                    value={`${result.frame_error_xy_px.toFixed(2)} px`}
                    note="Measured vs added frame-to-frame motion"
                  />
                  <Stat
                    label="Error over the whole path"
                    value={`${result.error_xy_px.toFixed(1)} px, ${result.error_angle_deg.toFixed(2)}°`}
                    note="Per-frame errors add up along the clip"
                  />
                </div>
                <DownloadLink
                  url={result.shaken_url}
                  label="Download shaken video"
                />
              </>
            )}
          </CardContent>
        </Card>

        {result && (
          <Card>
            <CardHeader>
              <CardTitle>Added and measured shake</CardTitle>
            </CardHeader>
            <CardContent className="flex flex-col gap-4">
              <ChartSwitch
                options={CHART_OPTIONS}
                value={chart}
                onChange={setChart}
              />
              <TwoLineChart
                xValues={result.shake[chart].map((_, frame) => frame)}
                before={result.shake[chart]}
                after={result.recovered[chart]}
                beforeName="added"
                afterName="measured"
                xUnit=""
                yUnit={chart === 'angle' ? ' rad' : ' px'}
              />
            </CardContent>
          </Card>
        )}
      </div>
    </div>
  );
}
