import type { CSSProperties, ReactNode } from 'react';
import { Link } from 'react-router-dom';
import { motion } from 'framer-motion';
import { ArrowUpRight } from 'lucide-react';
import { cn } from '../lib/cn';
import { hoverLift, riseItem, useMotionAllowed } from '../lib/motion';
import { ART, type ArtLayer, type ArtPalette } from './artPalettes';

export type { ArtPalette } from './artPalettes';

const MotionLink = motion.create(Link);

function layerStyle(l: ArtLayer): CSSProperties {
  const fill =
    l.kind === 'blob'
      ? `radial-gradient(closest-side, ${l.color} 0%, ${l.color} 35%, transparent 100%)`
      : `linear-gradient(90deg, transparent 0%, ${l.color} 25%, ${l.color} 75%, transparent 100%)`;
  return {
    left: `${l.left}%`,
    top: `${l.top}%`,
    width: `${l.width}%`,
    height: `${l.height}%`,
    background: fill,
    filter: `blur(${l.blur ?? 16}px)`,
    opacity: l.opacity ?? 1,
    transform: l.rotate ? `rotate(${l.rotate}deg)` : undefined,
    borderRadius: l.kind === 'streak' ? '999px' : '50%',
  };
}

/** The abstract art itself (also usable without the link frame). */
export function ArtCanvas({ palette, className }: { palette: ArtPalette; className?: string }) {
  const spec = ART[palette];
  return (
    <span
      className={cn('absolute inset-0 overflow-hidden', className)}
      style={{ background: spec.base }}
      aria-hidden="true"
    >
      {spec.layers.map((l, i) => (
        <span key={i} className="absolute" style={layerStyle(l)} />
      ))}
      <span className="art-grain" />
    </span>
  );
}

export interface ArtTileProps {
  to: string;
  label: string;
  /** Live detail under the label, e.g. "2 due this week". */
  detail?: ReactNode;
  palette: ArtPalette;
  className?: string;
  /** Accessible name when the visible text is not enough. */
  ariaLabel?: string;
}

/** Art tile: white 5px inner frame, radius 24, blurred-gradient art, label on a frosted fade. */
export function ArtTile({ to, label, detail, palette, className, ariaLabel }: ArtTileProps) {
  const motionAllowed = useMotionAllowed();
  return (
    <MotionLink
      to={to}
      aria-label={ariaLabel}
      variants={riseItem}
      whileHover={motionAllowed ? hoverLift : undefined}
      className={cn(
        'group relative block min-h-[150px] rounded-tile border border-white/90 bg-white/80 p-[5px]',
        'shadow-glass transition-shadow duration-200 hover:shadow-lift',
        className,
      )}
    >
      <span className="relative block h-full w-full overflow-hidden rounded-[19px]">
        <ArtCanvas palette={palette} />
        <span
          className="absolute inset-x-0 bottom-0 h-[58%] backdrop-blur-[6px]"
          style={{
            background:
              'linear-gradient(to top, rgba(255,255,255,0.8) 0%, rgba(255,255,255,0.45) 45%, rgba(255,255,255,0) 100%)',
            WebkitMaskImage: 'linear-gradient(to top, #000 45%, transparent 100%)',
            maskImage: 'linear-gradient(to top, #000 45%, transparent 100%)',
          }}
          aria-hidden="true"
        />
        <span className="absolute right-3 top-3 flex h-8 w-8 items-center justify-center rounded-full bg-white text-accent shadow-pill transition-transform duration-200 group-hover:rotate-12">
          <ArrowUpRight className="h-4 w-4" strokeWidth={2} aria-hidden="true" />
        </span>
        <span className="absolute bottom-3.5 left-4 right-4 flex flex-col">
          <span className="text-title font-medium text-ink-1">{label}</span>
          {detail != null && <span className="text-[13px] leading-5 text-ink-1/75">{detail}</span>}
        </span>
      </span>
    </MotionLink>
  );
}
