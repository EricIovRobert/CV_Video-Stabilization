import { useEffect, useState } from 'react';
import { Loader2 } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Label } from '@/components/ui/label';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import {
  Clip,
  FilterSpecs,
  RunSummary,
  StabilizeResult,
  fetchResults,
  runStabilize,
} from './api';
import { FILTER_NAMES, settingsText } from './labels';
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

type ChartChoice = 'x' | 'y' | 'angle' | 'frequency';
const CHART_OPTIONS: { value: ChartChoice; label: string }[] = [
  { value: 'x', label: 'Left-right' },
  { value: 'y', label: 'Up-down' },
  { value: 'angle', label: 'Rotation' },
  { value: 'frequency', label: 'Frequency' },
];

interface StabilizeTabProps {
  clips: Clip[];
  filters: FilterSpecs;
  onUploaded: (clipName: string) => void;
}

export default function StabilizeTab(props: StabilizeTabProps) {
  const [clipName, setClipName] = useState('');
  const [selectedFilter, setSelectedFilter] = useState('');
  const [parameterValues, setParameterValues] = useState<
    Record<string, number>
  >({});
  const [isRunning, setIsRunning] = useState(false);
  const [errorMessage, setErrorMessage] = useState('');
  const [result, setResult] = useState<StabilizeResult | null>(null);
  const [earlierRuns, setEarlierRuns] = useState<RunSummary[]>([]);
  const [chart, setChart] = useState<ChartChoice>('x');
  const filterItems = Object.keys(props.filters).map((name) => ({
    label: FILTER_NAMES[name] ?? name,
    value: name,
  }));

  useEffect(() => {
    if (!clipName && props.clips.length > 0) setClipName(props.clips[0].name);
  }, [props.clips]);

  useEffect(() => {
    const firstFilter = Object.keys(props.filters)[0];
    if (firstFilter && !selectedFilter) chooseFilter(firstFilter);
  }, [props.filters]);

  useEffect(() => {
    setResult(null);
    if (clipName) loadEarlierRuns();
  }, [clipName]);

  function loadEarlierRuns() {
    fetchResults(clipName)
      .then(setEarlierRuns)
      .catch(() => setEarlierRuns([]));
  }

  function chooseFilter(filterName: string) {
    setSelectedFilter(filterName);
    const defaults: Record<string, number> = {};
    for (const parameter of props.filters[filterName])
      defaults[parameter.name] = parameter.default;
    setParameterValues(defaults);
  }

  async function run() {
    setIsRunning(true);
    setErrorMessage('');
    try {
      setResult(await runStabilize(clipName, selectedFilter, parameterValues));
      loadEarlierRuns();
    } catch (error) {
      setErrorMessage((error as Error).message);
    } finally {
      setIsRunning(false);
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
              props.onUploaded(name);
              setClipName(name);
            }}
          />
          <div className="flex flex-col gap-2">
            <Label>Filter</Label>
            <Select
              items={filterItems}
              value={selectedFilter}
              onValueChange={(value) => value && chooseFilter(value)}
            >
              <SelectTrigger className="w-full">
                <SelectValue placeholder="Choose a filter" />
              </SelectTrigger>
              <SelectContent>
                {filterItems.map((item) => (
                  <SelectItem key={item.value} value={item.value}>
                    {item.label}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          {(props.filters[selectedFilter] ?? []).map((parameter) => (
            <NumberField
              key={parameter.name}
              id={`stabilize-${parameter.name}`}
              label={
                parameter.unit
                  ? `${parameter.name} (${parameter.unit})`
                  : parameter.name
              }
              value={parameterValues[parameter.name] ?? parameter.default}
              min={parameter.min}
              max={parameter.max}
              step={parameter.step}
              onChange={(value) =>
                setParameterValues({
                  ...parameterValues,
                  [parameter.name]: value,
                })
              }
            />
          ))}
          <Button onClick={run} disabled={isRunning || !clipName}>
            {isRunning && <Loader2 className="animate-spin" />}
            {isRunning ? 'Stabilizing...' : 'Stabilize'}
          </Button>
          {errorMessage && <ErrorText message={errorMessage} />}
        </CardContent>
      </Card>

      <div className="flex min-w-0 flex-col gap-6">
        <Card>
          <CardHeader>
            <CardTitle>Original and stabilized</CardTitle>
          </CardHeader>
          <CardContent className="flex flex-col gap-4">
            <BeforeAfterVideo
              url={result?.comparison_url}
              version={result?.created ?? ''}
              placeholder={
                isRunning
                  ? 'Stabilizing, this can take up to a minute.'
                  : 'Choose a clip and press Stabilize.'
              }
            />
            {result && (
              <>
                <div className="grid gap-4 sm:grid-cols-3">
                  <Stat
                    label="Shake above 2 Hz"
                    value={`${result.metrics.raw.shake_rms_px.toFixed(1)} → ${result.metrics.stabilized.shake_rms_px.toFixed(1)} px`}
                    note="Lower is better"
                  />
                  <Stat
                    label="Frame kept"
                    value={`${Math.round(result.metrics.crop_kept * 100)}%`}
                    note={
                      result.metrics.borders_show
                        ? 'Zoom limit reached: borders show'
                        : 'No borders'
                    }
                  />
                  <Stat
                    label="Stability score"
                    value={`${result.metrics.raw.stability_score.toFixed(2)} → ${result.metrics.stabilized.stability_score.toFixed(2)}`}
                    note="Higher is better"
                  />
                </div>
                <DownloadLink
                  url={result.stabilized_url}
                  label="Download stabilized video"
                />
              </>
            )}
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
              {chart === 'frequency' ? (
                <TwoLineChart
                  xValues={result.spectrum.frequency}
                  before={result.spectrum.raw.map((value) =>
                    value > 0 ? value : null,
                  )}
                  after={result.spectrum.stabilized.map((value) =>
                    value > 0 ? value : null,
                  )}
                  beforeName="original"
                  afterName="stabilized"
                  xUnit=" Hz"
                  yUnit=""
                  logScale
                />
              ) : (
                <TwoLineChart
                  xValues={result.path.raw[chart].map((_, frame) => frame)}
                  before={result.path.raw[chart]}
                  after={result.path.smooth[chart]}
                  beforeName="original path"
                  afterName="smoothed path"
                  xUnit=""
                  yUnit={chart === 'angle' ? ' rad' : ' px'}
                />
              )}
            </CardContent>
          </Card>
        )}

        {earlierRuns.length > 0 && (
          <Card>
            <CardHeader>
              <CardTitle>Runs on this clip</CardTitle>
            </CardHeader>
            <CardContent>
              <table className="w-full text-sm">
                <thead className="text-muted-foreground text-left">
                  <tr className="border-b">
                    <th className="py-2 pr-4 font-normal">Filter</th>
                    <th className="py-2 pr-4 font-normal">Shake above 2 Hz</th>
                    <th className="py-2 pr-4 font-normal">Frame kept</th>
                    <th className="py-2 font-normal"></th>
                  </tr>
                </thead>
                <tbody>
                  {earlierRuns.map((run) => (
                    <tr
                      key={run.stabilized_url}
                      className="border-b last:border-0"
                    >
                      <td className="py-2 pr-4">
                        {FILTER_NAMES[run.filter] ?? run.filter},{' '}
                        {settingsText(run.parameters)}
                      </td>
                      <td className="py-2 pr-4 tabular-nums">
                        {run.metrics.raw.shake_rms_px.toFixed(1)} →{' '}
                        {run.metrics.stabilized.shake_rms_px.toFixed(1)} px
                      </td>
                      <td className="py-2 pr-4 tabular-nums">
                        {Math.round(run.metrics.crop_kept * 100)}%
                      </td>
                      <td className="py-2">
                        <DownloadLink
                          url={run.stabilized_url}
                          label="Download"
                        />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </CardContent>
          </Card>
        )}
      </div>
    </div>
  );
}
