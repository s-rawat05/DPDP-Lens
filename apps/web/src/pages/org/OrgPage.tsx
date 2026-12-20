import { useCurrentMe } from '../../layout/meContext';
import { admin, orgText as t } from '../../strings';
import { SampleBadge, Stagger } from '../../ui';
import { PageHeader } from '../ledger/PageHeader';
import { OrgForm } from './OrgForm';

/** Organisation profile: name, type, privacy contact and time limits (PATCH /api/org). */
export default function OrgPage() {
  const me = useCurrentMe();
  return (
    <Stagger className="flex flex-col gap-5">
      <PageHeader
        title={admin.orgTitle}
        intro={t.intro}
        meta={
          me.org.is_sample && (
            <>
              <SampleBadge />
              <span className="text-[13px] text-ink-2">{t.sampleNote}</span>
            </>
          )
        }
      />
      <OrgForm org={me.org} canEdit={me.user.role === 'owner'} />
    </Stagger>
  );
}
