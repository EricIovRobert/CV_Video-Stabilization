// Pieces used by both the Stabilize and the Shake tab
import { useRef, useState } from 'react';
import { Download, Loader2, Upload } from 'lucide-react';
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
import { Button, buttonVariants } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { cn } from '@/lib/utils';
import { Clip, uploadClip } from './api';

export function ClipPicker(props: {
  clips: Clip[];
  value: string;
  onChange: (clipName: string) => void;
  onUploaded: (clipName: string) => void;
}) {
  const fileInput = useRef<HTMLInputElement>(null);
  const [isUploading, setIsUploading] = useState(false);
  const [errorMessage, setErrorMessage] = useState('');
  const clip = props.clips.find((candidate) => candidate.name === props.value);
  const items = props.clips.map((candidate) => ({
    label: candidate.name,
    value: candidate.name,
  }));

  async function upload(file: File) {
    setIsUploading(true);
    setErrorMessage('');
    try {
      props.onUploaded((await uploadClip(file)).name);
    } catch (error) {
      setErrorMessage((error as Error).message);
    } finally {
      setIsUploading(false);
    }
  }

  return (
    <div className="flex flex-col gap-2">
      <Label>Clip</Label>
      <Select
        items={items}
        value={props.value}
        onValueChange={(value) => value && props.onChange(value)}
      >
        <SelectTrigger className="w-full">
          <SelectValue placeholder="Choose a clip" />
        </SelectTrigger>
        <SelectContent>
          {items.map((item) => (
            <SelectItem key={item.value} value={item.value}>
              {item.label}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
      {clip && (
        <p className="text-muted-foreground text-xs">
          {clip.width}x{clip.height}, {clip.fps} fps, {clip.frames} frames
        </p>
      )}
      <Button
        variant="outline"
        size="sm"
        disabled={isUploading}
        onClick={() => fileInput.current?.click()}
      >
        {isUploading ? <Loader2 className="animate-spin" /> : <Upload />}
        {isUploading ? 'Uploading...' : 'Upload video'}
      </Button>
      <input
        ref={fileInput}
        type="file"
        accept="video/*"
        className="hidden"
        onChange={(event) => {
          const file = event.target.files?.[0];
          if (file) upload(file);
          event.target.value = ''; // allows choosing the same file again
        }}
      />
      {errorMessage && <ErrorText message={errorMessage} />}
    </div>
  );
}

export function NumberField(props: {
  id: string;
  label: string;
  value: number;
  min: number;
  max: number;
  step: number;
  onChange: (value: number) => void;
}) {
  return (
    <div className="flex flex-col gap-2">
      <Label htmlFor={props.id}>{props.label}</Label>
      <Input
        id={props.id}
        type="number"
        min={props.min}
        max={props.max}
        step={props.step}
        value={props.value}
        onChange={(event) => props.onChange(Number(event.target.value))}
      />
    </div>
  );
}

export function ErrorText({ message }: { message: string }) {
  return (
    <p className="text-destructive text-sm" role="alert">
      {message}
    </p>
  );
}

export function DownloadLink(props: { url: string; label: string }) {
  return (
    <a
      className={buttonVariants({ variant: 'outline', size: 'sm' })}
      href={props.url}
      download
    >
      <Download />
      {props.label}
    </a>
  );
}

// Before/after video, or a placeholder until there is a result
export function BeforeAfterVideo(props: {
  url?: string;
  version: string;
  placeholder: string;
}) {
  if (!props.url) {
    return (
      <div className="bg-muted text-muted-foreground flex h-72 items-center justify-center rounded-md px-6 text-center text-sm">
        {props.placeholder}
      </div>
    );
  }
  return (
    <video
      key={props.url + props.version}
      src={`${props.url}?v=${encodeURIComponent(props.version)}`}
      className="bg-muted max-h-[60vh] w-full rounded-md object-contain"
      controls
      autoPlay
      loop
      muted
    />
  );
}

export function Stat(props: { label: string; value: string; note?: string }) {
  return (
    <div className="rounded-md border p-3">
      <p className="text-muted-foreground text-xs">{props.label}</p>
      <p className="text-lg font-semibold tabular-nums">{props.value}</p>
      {props.note && (
        <p className="text-muted-foreground text-xs">{props.note}</p>
      )}
    </div>
  );
}

// Small row of buttons to switch which chart is shown
export function ChartSwitch<T extends string>(props: {
  options: { value: T; label: string }[];
  value: T;
  onChange: (value: T) => void;
}) {
  return (
    <div className="bg-muted inline-flex w-fit rounded-lg p-1">
      {props.options.map((option) => (
        <button
          key={option.value}
          type="button"
          aria-pressed={option.value === props.value}
          onClick={() => props.onChange(option.value)}
          className={cn(
            'rounded-md px-3 py-1 text-sm',
            option.value === props.value
              ? 'bg-background shadow-sm'
              : 'text-muted-foreground',
          )}
        >
          {option.label}
        </button>
      ))}
    </div>
  );
}

// Gray line = before, blue line = after
export function TwoLineChart(props: {
  xValues: number[];
  before: (number | null)[];
  after: (number | null)[];
  beforeName: string;
  afterName: string;
  xUnit: string;
  yUnit: string;
  logScale?: boolean;
}) {
  const rows = props.xValues.map((x, index) => ({
    x,
    [props.beforeName]: props.before[index],
    [props.afterName]: props.after[index],
  }));
  return (
    <ResponsiveContainer width="100%" height={260}>
      <LineChart data={rows} margin={{ top: 4, right: 8, bottom: 4, left: 0 }}>
        <CartesianGrid stroke="#e5e5e5" vertical={false} />
        <XAxis
          dataKey="x"
          type="number"
          domain={['dataMin', 'dataMax']}
          tick={{ fontSize: 12 }}
          unit={props.xUnit}
        />
        <YAxis
          tick={{ fontSize: 12 }}
          width={64}
          unit={props.logScale ? undefined : props.yUnit}
          scale={props.logScale ? 'log' : 'auto'}
          domain={['auto', 'auto']}
          allowDataOverflow={props.logScale}
          tickFormatter={
            props.logScale
              ? (value: number) => value.toExponential(0)
              : undefined
          }
        />
        <Tooltip />
        <Legend />
        <Line
          dataKey={props.beforeName}
          stroke="#a3a3a3"
          strokeWidth={2}
          dot={false}
          isAnimationActive={false}
        />
        <Line
          dataKey={props.afterName}
          stroke="#2563eb"
          strokeWidth={2}
          dot={false}
          isAnimationActive={false}
        />
      </LineChart>
    </ResponsiveContainer>
  );
}
