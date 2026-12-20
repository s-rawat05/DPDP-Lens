import { Link } from 'react-router-dom';
import { errorMessage } from '../../api/client';
import { useNotices } from '../../api/hooks';
import { admin, noticesText as t } from '../../strings';
import { buttonClasses, EmptyState, ErrorState, LoadingState, Stagger } from '../../ui';
import { PageHeader } from '../ledger/PageHeader';
import { NoticeCard } from './NoticeCard';

/** Notice pages: every notice version with its public link, QR code and ledger counts. */
export default function NoticesPage() {
  const notices = useNotices();
  const list = notices.data ?? [];

  let body;
  if (notices.isPending) body = <LoadingState />;
  else if (notices.isError)
    body = (
      <ErrorState
        title={t.loadError}
        body={errorMessage(notices.error)}
        onRetry={() => void notices.refetch()}
      />
    );
  else if (list.length === 0)
    body = (
      <EmptyState
        title={t.empty}
        body={t.emptyBody}
        action={
          <Link to="/reports" className={buttonClasses('primary')}>
            {t.toReports}
          </Link>
        }
      />
    );
  else
    body = (
      <Stagger className="grid grid-cols-1 gap-5 xl:grid-cols-2">
        {list.map((n) => (
          <NoticeCard key={n.id} notice={n} />
        ))}
      </Stagger>
    );

  return (
    <div className="flex flex-col gap-5">
      <Stagger>
        <PageHeader title={admin.noticesTitle} intro={t.intro} />
      </Stagger>
      {body}
    </div>
  );
}
