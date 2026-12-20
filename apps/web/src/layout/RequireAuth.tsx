import { Navigate, useLocation } from 'react-router-dom';
import { useMe } from '../api/hooks';
import { errorMessage } from '../api/client';
import { ErrorState, LoadingState } from '../ui';
import { AppLayout } from './AppLayout';

/** Guards the signed-in area with /api/me; signed-out visitors go to /login and come back after. */
export function RequireAuth() {
  const me = useMe();
  const location = useLocation();

  if (me.isPending) {
    return (
      <div className="flex min-h-screen items-center justify-center p-6">
        <LoadingState bare />
      </div>
    );
  }
  if (me.isError) {
    return (
      <div className="mx-auto flex min-h-screen max-w-lg items-center p-6">
        <ErrorState body={errorMessage(me.error)} onRetry={() => void me.refetch()} />
      </div>
    );
  }
  if (!me.data) {
    return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />;
  }
  return <AppLayout me={me.data} />;
}
