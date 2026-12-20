import { Link } from 'react-router-dom';
import { common, notFound } from '../strings';
import { buttonClasses, Disclaimer, GlassCard, Orb } from '../ui';

export default function NotFound() {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center gap-6 p-6">
      <GlassCard
        variant="strong"
        rise={false}
        className="flex w-full max-w-md flex-col items-center px-8 py-12 text-center"
      >
        <Orb size="lg" />
        <h1 className="mt-6 text-[24px] font-medium leading-8 text-ink-1">{notFound.title}</h1>
        <p className="mt-2 text-body text-ink-2">{notFound.body}</p>
        <Link to="/" className={buttonClasses('primary', 'md', 'mt-6')}>
          {common.backToDashboard}
        </Link>
      </GlassCard>
      <Disclaimer />
    </div>
  );
}
