import { StrictMode, Suspense } from 'react';
import { createRoot } from 'react-dom/client';
import { RouterProvider } from 'react-router-dom';
import { MotionConfig } from 'framer-motion';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import '@fontsource/poppins/400.css';
import '@fontsource/poppins/500.css';
import '@fontsource/poppins/600.css';
import '@fontsource/noto-sans-devanagari/400.css';
import '@fontsource/noto-sans-devanagari/500.css';
import '@fontsource/noto-sans-devanagari/600.css';
import './styles/tokens.css';
import './styles/index.css';
import { ApiError, isPublicPath, setUnauthorisedHandler } from './api/client';
import { queryKeys } from './api/hooks';
import { router } from './App';
import { LoadingState, ToastProvider } from './ui';

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 15_000,
      refetchOnWindowFocus: false,
      // Never retry client errors (4xx); retry network/server errors twice.
      retry: (count, err) => !(err instanceof ApiError && err.status < 500) && count < 2,
    },
  },
});

// A 401 anywhere in the signed-in app: forget cached data and go to /login, then come back.
setUnauthorisedHandler(() => {
  const { pathname, search } = window.location;
  if (isPublicPath(pathname)) return;
  queryClient.clear();
  queryClient.setQueryData(queryKeys.me, null);
  void router.navigate('/login', { replace: true, state: { from: pathname + search } });
});

const root = document.getElementById('root');
if (!root) throw new Error('Missing #root element');

createRoot(root).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <MotionConfig reducedMotion="user">
        <ToastProvider>
          <Suspense fallback={<LoadingState bare className="min-h-screen justify-center" />}>
            <RouterProvider router={router} />
          </Suspense>
        </ToastProvider>
      </MotionConfig>
    </QueryClientProvider>
  </StrictMode>,
);
