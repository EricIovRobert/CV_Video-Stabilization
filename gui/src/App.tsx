import { useEffect, useState } from 'react';
import { Button } from '@/components/ui/button';
import { cn } from '@/lib/utils';
import { Clip, FilterSpecs, fetchClips, fetchFilters } from './api';
import CompareTab from './CompareTab';
import ShakeTab from './ShakeTab';
import StabilizeTab from './StabilizeTab';

type Tab = 'stabilize' | 'shake' | 'compare';
const TAB_NAMES: Record<Tab, string> = {
  stabilize: 'Stabilize',
  shake: 'Shake',
  compare: 'Compare',
};

export default function App() {
  const [clips, setClips] = useState<Clip[]>([]);
  const [filters, setFilters] = useState<FilterSpecs>({});
  const [activeTab, setActiveTab] = useState<Tab>('stabilize');
  const [loadError, setLoadError] = useState('');

  useEffect(() => {
    Promise.all([fetchClips(), fetchFilters()])
      .then(([clipList, filterSpecs]) => {
        setClips(clipList);
        setFilters(filterSpecs);
      })
      .catch((error: Error) =>
        setLoadError(
          `Cannot reach the backend (${error.message}). Start it with: .venv/bin/uvicorn server:app --port 8000`,
        ),
      );
  }, []);

  // A new clip (upload or shaken) shows up in both tabs
  async function reloadClips() {
    setClips(await fetchClips());
  }

  return (
    <div className="bg-muted/40 min-h-screen">
      <header className="bg-background border-b">
        <div className="mx-auto flex max-w-7xl items-center gap-6 px-6 py-3">
          <h1 className="text-lg font-semibold">Video stabilizer</h1>
          <nav className="flex gap-1">
            {(Object.keys(TAB_NAMES) as Tab[]).map((tab) => (
              <Button
                key={tab}
                variant={activeTab === tab ? 'secondary' : 'ghost'}
                aria-pressed={activeTab === tab}
                onClick={() => setActiveTab(tab)}
              >
                {TAB_NAMES[tab]}
              </Button>
            ))}
          </nav>
        </div>
      </header>
      <main className="mx-auto max-w-7xl px-6 py-6">
        {loadError && (
          <p className="text-destructive mb-6 text-sm" role="alert">
            {loadError}
          </p>
        )}
        {/* Both tabs stay mounted, so switching keeps their results */}
        <div className={cn(activeTab !== 'stabilize' && 'hidden')}>
          <StabilizeTab
            clips={clips}
            filters={filters}
            onUploaded={reloadClips}
          />
        </div>
        <div className={cn(activeTab !== 'shake' && 'hidden')}>
          <ShakeTab clips={clips} onClipAdded={reloadClips} />
        </div>
        <div className={cn(activeTab !== 'compare' && 'hidden')}>
          <CompareTab clips={clips} onUploaded={reloadClips} />
        </div>
      </main>
    </div>
  );
}
