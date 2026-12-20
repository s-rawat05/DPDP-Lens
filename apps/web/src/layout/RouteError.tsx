import { isRouteErrorResponse, Link, useRouteError } from 'react-router-dom';
import { common, notFound } from '../strings';
import { Button, buttonClasses, ErrorState } from '../ui';

/** Router-level error screen (e.g. a page failed to load after an update). Plain language only. */
export function RouteError() {
  const error = useRouteError();
  const missing = isRouteErrorResponse(error) && error.status === 404;
  return (
    <div className="mx-auto flex min-h-screen max-w-lg items-center p-6">
      <ErrorState
        title={missing ? notFound.title : undefined}
        body={missing ? notFound.body : common.genericError}
        action={
          <>
            <Button variant="soft" onClick={() => window.location.reload()}>
              {common.retry}
            </Button>
            <Link to="/" className={buttonClasses('ghost')}>
              {common.backToDashboard}
            </Link>
          </>
        }
      />
    </div>
  );
}
