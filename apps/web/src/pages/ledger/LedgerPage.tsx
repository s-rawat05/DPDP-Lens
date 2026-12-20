import { useSearchParams } from 'react-router-dom';
import { useConsents, useOutbox, useRequests } from '../../api/hooks';
import { admin, ledgerText as t } from '../../strings';
import { Stagger, TabPanel, Tabs, type TabItem } from '../../ui';
import { ConsentsPanel } from './ConsentsPanel';
import { InboxPanel } from './InboxPanel';
import { parseStatus, parseTab, TABS, type LedgerTab, type StatusFilter } from './ledgerParams';
import { PageHeader } from './PageHeader';
import { RemindersControl } from './RemindersControl';
import { RequestsPanel } from './RequestsPanel';

const ID = 'ledger';

/** Consent & Requests (docs/SPEC.md 15.6): ?tab=requests|consents|inbox, ?status= for requests. */
export default function LedgerPage() {
  const [params, setParams] = useSearchParams();
  const tab = parseTab(params.get('tab'));
  const status = parseStatus(params.get('status'));

  // Counts for the tab labels (the same queries the panels use, so no extra requests).
  const requests = useRequests();
  const consents = useConsents();
  const outbox = useOutbox();
  const counts: Record<LedgerTab, number | undefined> = {
    requests: requests.data?.length,
    consents: consents.data?.length,
    inbox: outbox.data?.length,
  };
  const items: TabItem<LedgerTab>[] = TABS.map((id) => ({
    id,
    label: t.tabs[id],
    count: counts[id],
  }));

  const update = (next: { tab?: LedgerTab; status?: StatusFilter }) => {
    const p = new URLSearchParams(params);
    const nextTab = next.tab ?? tab;
    p.set('tab', nextTab);
    const nextStatus = next.status ?? status;
    if (nextTab === 'requests' && nextStatus !== 'all') p.set('status', nextStatus);
    else p.delete('status');
    setParams(p, { replace: true });
  };

  return (
    <Stagger className="flex flex-col gap-5">
      <PageHeader title={admin.ledgerTitle} intro={t.intro} actions={<RemindersControl />} />
      <Tabs
        idBase={ID}
        label={t.tabsLabel}
        items={items}
        value={tab}
        onChange={(id) => update({ tab: id })}
        className="self-start"
      />
      <TabPanel idBase={ID} id="requests" value={tab}>
        <RequestsPanel filter={status} onFilterChange={(s) => update({ status: s })} />
      </TabPanel>
      <TabPanel idBase={ID} id="consents" value={tab}>
        <ConsentsPanel />
      </TabPanel>
      <TabPanel idBase={ID} id="inbox" value={tab}>
        <InboxPanel />
      </TabPanel>
    </Stagger>
  );
}
