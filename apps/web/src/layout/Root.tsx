import { Outlet, ScrollRestoration } from 'react-router-dom';
import { Backdrop } from './Backdrop';

/** Root: the pastel backdrop sits behind every screen (signed-in, auth and public pages). */
export function Root() {
  return (
    <>
      <Backdrop />
      <Outlet />
      <ScrollRestoration />
    </>
  );
}
