import { lazy } from 'react';
import { createBrowserRouter } from 'react-router-dom';
import { Root } from './layout/Root';
import { RequireAuth } from './layout/RequireAuth';
import { RouteError } from './layout/RouteError';

// Pages are code-split; each default-exports its screen component.
const DashboardPage = lazy(() => import('./pages/dashboard/DashboardPage'));
const LoginPage = lazy(() => import('./pages/auth/LoginPage'));
const SignupPage = lazy(() => import('./pages/auth/SignupPage'));
const NotFound = lazy(() => import('./pages/NotFound'));
// web-scan
const NewScanPage = lazy(() => import('./pages/scan/NewScanPage'));
const ScanPage = lazy(() => import('./pages/scan/ScanPage'));
const ReportsPage = lazy(() => import('./pages/reports/ReportsPage'));
const ReportPage = lazy(() => import('./pages/report/ReportPage'));
const FixPage = lazy(() => import('./pages/fix/FixPage'));
// web-admin
const LedgerPage = lazy(() => import('./pages/ledger/LedgerPage'));
const RulesPage = lazy(() => import('./pages/rules/RulesPage'));
const RuleDetailPage = lazy(() => import('./pages/rules/RuleDetailPage'));
const OrgPage = lazy(() => import('./pages/org/OrgPage'));
const NoticesPage = lazy(() => import('./pages/notices/NoticesPage'));
const SettingsPage = lazy(() => import('./pages/settings/SettingsPage'));
const PublicNoticePage = lazy(() => import('./pages/public/PublicNoticePage'));

export const router = createBrowserRouter([
  {
    element: <Root />,
    errorElement: <RouteError />,
    children: [
      { path: '/login', element: <LoginPage /> },
      { path: '/signup', element: <SignupPage /> },
      { path: '/p/:orgSlug/n/:noticeId', element: <PublicNoticePage /> },
      {
        element: <RequireAuth />,
        children: [
          { index: true, element: <DashboardPage /> },
          { path: 'scan/new', element: <NewScanPage /> },
          { path: 'scans/:id', element: <ScanPage /> },
          { path: 'reports', element: <ReportsPage /> },
          { path: 'reports/:id', element: <ReportPage /> },
          { path: 'fixes/:id', element: <FixPage /> },
          { path: 'ledger', element: <LedgerPage /> },
          { path: 'rules', element: <RulesPage /> },
          { path: 'rules/:ruleId', element: <RuleDetailPage /> },
          { path: 'org', element: <OrgPage /> },
          { path: 'notices', element: <NoticesPage /> },
          { path: 'settings', element: <SettingsPage /> },
        ],
      },
      { path: '*', element: <NotFound /> },
    ],
  },
]);
