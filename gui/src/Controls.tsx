import { Clip, FilterSpecs } from './api';

interface ControlsProps {
  clips: Clip[];
  filters: FilterSpecs;
  selectedClip: string;
  selectedFilter: string;
  parameterValues: Record<string, number>;
  isRunning: boolean;
  onClipChange: (clipName: string) => void;
  onFilterChange: (filterName: string) => void;
  onParameterChange: (name: string, value: number) => void;
  onRun: () => void;
}

export default function Controls(props: ControlsProps) {
  const clipInfo = props.clips.find((clip) => clip.name === props.selectedClip);
  const parameters = props.filters[props.selectedFilter] ?? [];

  return (
    <div className="controls">
      <label>
        Clip
        <select
          value={props.selectedClip}
          onChange={(event) => props.onClipChange(event.target.value)}
        >
          {props.clips.map((clip) => (
            <option key={clip.name} value={clip.name}>
              {clip.name}
            </option>
          ))}
        </select>
      </label>
      {clipInfo && (
        <p className="clip-info">
          {clipInfo.width}x{clipInfo.height}, {clipInfo.fps} fps,{' '}
          {clipInfo.frames} frames
        </p>
      )}

      <label>
        Filter
        <select
          value={props.selectedFilter}
          onChange={(event) => props.onFilterChange(event.target.value)}
        >
          {Object.keys(props.filters).map((filterName) => (
            <option key={filterName} value={filterName}>
              {filterName}
            </option>
          ))}
        </select>
      </label>

      {parameters.map((parameter) => (
        <label key={parameter.name}>
          {parameter.name} {parameter.unit && `(${parameter.unit})`}
          <input
            type="number"
            min={parameter.min}
            max={parameter.max}
            step={parameter.step}
            value={props.parameterValues[parameter.name] ?? parameter.default}
            onChange={(event) =>
              props.onParameterChange(
                parameter.name,
                Number(event.target.value),
              )
            }
          />
        </label>
      ))}

      <button
        onClick={props.onRun}
        disabled={props.isRunning || !props.selectedClip}
      >
        {props.isRunning ? 'Running...' : 'Run'}
      </button>
    </div>
  );
}
