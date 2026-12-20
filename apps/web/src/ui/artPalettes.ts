/**
 * Abstract art for ArtTile: layered blurred blobs and streaks (no images).
 * Coordinates are percentages of the tile; blur in px.
 */
export type ArtPalette = 'scan' | 'reports' | 'requests' | 'consent' | 'rules';

export interface ArtLayer {
  kind: 'blob' | 'streak';
  color: string;
  left: number;
  top: number;
  width: number;
  height: number;
  rotate?: number;
  blur?: number;
  opacity?: number;
}

export interface ArtSpec {
  base: string;
  layers: ArtLayer[];
}

export const ART: Record<ArtPalette, ArtSpec> = {
  // pink / lavender with orange streaks
  scan: {
    base: 'linear-gradient(165deg, #D9C8F2 0%, #F2BBD3 46%, #FBE5EE 100%)',
    layers: [
      { kind: 'blob', color: '#BFA6EE', left: -12, top: -30, width: 70, height: 80, blur: 26 },
      { kind: 'blob', color: '#F39BC0', left: 38, top: -10, width: 62, height: 70, blur: 28 },
      {
        kind: 'streak',
        color: '#F7804A',
        left: 6,
        top: 30,
        width: 92,
        height: 9,
        rotate: -7,
        blur: 7,
        opacity: 0.85,
      },
      {
        kind: 'streak',
        color: '#FFB38C',
        left: 18,
        top: 44,
        width: 80,
        height: 7,
        rotate: -5,
        blur: 8,
        opacity: 0.9,
      },
      {
        kind: 'streak',
        color: '#FF8A6B',
        left: 52,
        top: 24,
        width: 50,
        height: 5,
        rotate: -9,
        blur: 5,
        opacity: 0.7,
      },
      {
        kind: 'blob',
        color: '#FFFFFF',
        left: -10,
        top: 62,
        width: 120,
        height: 60,
        blur: 22,
        opacity: 0.75,
      },
    ],
  },
  // peach / green
  reports: {
    base: 'linear-gradient(170deg, #F7D2BE 0%, #F4E6D6 60%, #FBF4EC 100%)',
    layers: [
      { kind: 'blob', color: '#F5A57F', left: -20, top: -10, width: 70, height: 75, blur: 26 },
      {
        kind: 'streak',
        color: '#7ED39A',
        left: 30,
        top: 16,
        width: 90,
        height: 22,
        rotate: -16,
        blur: 12,
        opacity: 0.9,
      },
      {
        kind: 'streak',
        color: '#C8EFA9',
        left: 20,
        top: 34,
        width: 80,
        height: 10,
        rotate: -14,
        blur: 10,
        opacity: 0.85,
      },
      { kind: 'blob', color: '#FFD3A8', left: 50, top: 46, width: 60, height: 40, blur: 22 },
      {
        kind: 'blob',
        color: '#FFFFFF',
        left: -10,
        top: 66,
        width: 120,
        height: 55,
        blur: 20,
        opacity: 0.8,
      },
    ],
  },
  // blue / pink
  requests: {
    base: 'linear-gradient(180deg, #AFC2EE 0%, #D9C6EC 50%, #F5D3DE 100%)',
    layers: [
      { kind: 'blob', color: '#8DA6EA', left: -14, top: -10, width: 55, height: 90, blur: 22 },
      {
        kind: 'streak',
        color: '#F5A3BF',
        left: 40,
        top: 10,
        width: 14,
        height: 90,
        rotate: 6,
        blur: 9,
        opacity: 0.85,
      },
      {
        kind: 'streak',
        color: '#FBC1A9',
        left: 62,
        top: 0,
        width: 12,
        height: 90,
        rotate: 4,
        blur: 10,
        opacity: 0.8,
      },
      { kind: 'blob', color: '#F6B2C8', left: 60, top: 30, width: 60, height: 60, blur: 26 },
      {
        kind: 'blob',
        color: '#FFFFFF',
        left: -10,
        top: 70,
        width: 120,
        height: 50,
        blur: 20,
        opacity: 0.8,
      },
    ],
  },
  // mint / peach
  consent: {
    base: 'linear-gradient(170deg, #D3EEDF 0%, #EAF1E4 45%, #F8E1D2 100%)',
    layers: [
      { kind: 'blob', color: '#9EDCBE', left: -16, top: -20, width: 70, height: 70, blur: 24 },
      { kind: 'blob', color: '#B7E7CF', left: 40, top: 8, width: 70, height: 40, blur: 20 },
      {
        kind: 'streak',
        color: '#F6B896',
        left: 0,
        top: 46,
        width: 110,
        height: 16,
        rotate: -6,
        blur: 12,
        opacity: 0.85,
      },
      { kind: 'blob', color: '#F9CDB4', left: 46, top: 50, width: 64, height: 40, blur: 22 },
      {
        kind: 'blob',
        color: '#FFFFFF',
        left: -10,
        top: 70,
        width: 120,
        height: 50,
        blur: 18,
        opacity: 0.8,
      },
    ],
  },
  // orange flame
  rules: {
    base: 'linear-gradient(160deg, #C9C3EC 0%, #E7CDE6 50%, #F6D9DF 100%)',
    layers: [
      {
        kind: 'blob',
        color: '#F26B3A',
        left: 22,
        top: 18,
        width: 56,
        height: 80,
        rotate: -12,
        blur: 16,
      },
      {
        kind: 'blob',
        color: '#FF9C45',
        left: 34,
        top: 8,
        width: 40,
        height: 70,
        rotate: 14,
        blur: 14,
      },
      {
        kind: 'streak',
        color: '#FFD36E',
        left: 36,
        top: 30,
        width: 30,
        height: 46,
        rotate: -20,
        blur: 12,
        opacity: 0.95,
      },
      {
        kind: 'streak',
        color: '#FF7A45',
        left: 10,
        top: 40,
        width: 50,
        height: 10,
        rotate: -38,
        blur: 8,
        opacity: 0.8,
      },
      {
        kind: 'blob',
        color: '#FFFFFF',
        left: 38,
        top: 36,
        width: 20,
        height: 22,
        blur: 12,
        opacity: 0.7,
      },
    ],
  },
};

/** Small circular swatch of a palette (e.g. the last-scan thumbnail). */
export function artSwatch(palette: ArtPalette): string {
  const spec = ART[palette];
  const [a, b] = spec.layers.filter((l) => l.kind === 'blob' || l.kind === 'streak');
  return `radial-gradient(circle at 30% 30%, ${a.color} 0%, transparent 60%), radial-gradient(circle at 70% 60%, ${b.color} 0%, transparent 65%), ${spec.base}`;
}
