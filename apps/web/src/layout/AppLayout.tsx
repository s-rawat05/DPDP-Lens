import { Suspense, useState } from 'react';
import { Outlet } from 'react-router-dom';
import type { Me } from '../api/types';
import { common, nav } from '../strings';
import { Disclaimer, Drawer, LoadingState } from '../ui';
import { MeContext } from './meContext';
import { SampleBanner } from './SampleBanner';
import { Sidebar } from './Sidebar';
import { Topbar } from './Topbar';
import { TopbarSlotContext } from './topbarSlot';

/** Signed-in shell: sidebar (full at lg+, icon rail on tablets, drawer on phones), top bar, footer. */
export function AppLayout({ me }: { me: Me }) {
  const [slotEl, setSlotEl] = useState<HTMLDivElement | null>(null);
  const [menuOpen, setMenuOpen] = useState(false);

  return (
    <MeContext.Provider value={me}>
      <TopbarSlotContext.Provider value={slotEl}>
        <a
          href="#main"
          className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded-pill focus:bg-white focus:px-4 focus:py-2 focus:shadow-pill"
        >
          {nav.skipToContent}
        </a>
        <div className="mx-auto flex min-h-screen max-w-[1560px] gap-5 px-4 py-4 md:px-5 lg:gap-6 lg:px-6 lg:py-6">
          <aside className="sticky top-4 hidden h-fit shrink-0 md:block lg:top-6">
            <Sidebar compact className="lg:hidden" />
            <Sidebar className="hidden w-[248px] lg:flex" />
          </aside>
          <div className="flex min-w-0 flex-1 flex-col gap-5">
            <Topbar slotRef={setSlotEl} onOpenMenu={() => setMenuOpen(true)} />
            {me.org.is_sample && <SampleBanner />}
            <main id="main" tabIndex={-1} className="flex-1 focus-visible:outline-none">
              <Suspense fallback={<LoadingState />}>
                <Outlet />
              </Suspense>
            </main>
            <Disclaimer className="justify-center pt-2" />
          </div>
        </div>
        <Drawer
          open={menuOpen}
          onClose={() => setMenuOpen(false)}
          title={common.appName}
          side="left"
          size="sm"
        >
          <Sidebar onNavigate={() => setMenuOpen(false)} />
        </Drawer>
      </TopbarSlotContext.Provider>
    </MeContext.Provider>
  );
}
