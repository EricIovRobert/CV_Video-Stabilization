import { useEffect, useState } from 'react';
import {
  Clip,
  FilterSpecs,
  StabilizeResult,
  fetchClips,
  fetchFilters,
  runStabilize,
} from './api';
import Controls from './Controls';
import { PathChart, SpectrumChart } from './Charts';
import MetricsTable from './MetricsTable';

export default function App() {
  const [clips, setClips] = useState<Clip[]>([]);
  const [filters, setFilters] = useState<FilterSpecs>({});
  const [selectedClip, setSelectedClip] = useState('');
  const [selectedFilter, setSelectedFilter] = useState('');
  const [parameterValues, setParameterValues] = useState<
    Record<string, number>
  >({});
  const [isRunning, setIsRunning] = useState(false);
  const [errorMessage, setErrorMessage] = useState('');
  const [result, setResult] = useState<StabilizeResult | null>(null);
  const [videoVersion, setVideoVersion] = useState(0); // forces the browser to reload a re-rendered video

  useEffect(() => {
    Promise.all([fetchClips(), fetchFilters()])
      .then(([clipList, filterSpecs]) => {
        setClips(clipList);
        setFilters(filterSpecs);
        if (clipList.length > 0) setSelectedClip(clipList[0].name);
        const firstFilter = Object.keys(filterSpecs)[0];
        if (firstFilter) chooseFilter(firstFilter, filterSpecs);
      })
      .catch((error: Error) =>
        setErrorMessage(`Backend not reachable: ${error.message}`),
      );
  }, []);

  function chooseFilter(
    filterName: string,
    filterSpecs: FilterSpecs = filters,
  ) {
    setSelectedFilter(filterName);
    const defaults: Record<string, number> = {};
    for (const parameter of filterSpecs[filterName])
      defaults[parameter.name] = parameter.default;
    setParameterValues(defaults);
  }

  async function run() {
    setIsRunning(true);
    setErrorMessage('');
    try {
      setResult(
        await runStabilize(selectedClip, selectedFilter, parameterValues),
      );
      setVideoVersion((version) => version + 1);
    } catch (error) {
      setErrorMessage((error as Error).message);
    } finally {
      setIsRunning(false);
    }
  }

  return (
    <div className="layout">
      <aside className="sidebar">
        <h1>Video Stabilizer</h1>
        <Controls
          clips={clips}
          filters={filters}
          selectedClip={selectedClip}
          selectedFilter={selectedFilter}
          parameterValues={parameterValues}
          isRunning={isRunning}
          onClipChange={setSelectedClip}
          onFilterChange={(filterName) => chooseFilter(filterName)}
          onParameterChange={(name, value) =>
            setParameterValues({ ...parameterValues, [name]: value })
          }
          onRun={run}
        />
        {errorMessage && <p className="error">{errorMessage}</p>}
      </aside>

      <main className="content">
        {!result && !isRunning && (
          <p className="hint">Pick a clip and a filter, then press Run.</p>
        )}
        {isRunning && (
          <p className="hint">
            Running: tracking, smoothing, rendering, then measuring the result.
            This can take a minute.
          </p>
        )}
        {result && (
          <>
            <video
              key={videoVersion}
              src={`${result.comparison_url}?v=${videoVersion}`}
              controls
              autoPlay
              loop
              muted
            />
            <MetricsTable metrics={result.metrics} />
            <div className="charts">
              <PathChart path={result.path} />
              <SpectrumChart spectrum={result.spectrum} />
            </div>
          </>
        )}
      </main>
    </div>
  );
}
