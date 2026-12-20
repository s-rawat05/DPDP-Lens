import { createContext } from 'react';

/** DOM node in the top bar where a page can portal its own controls (e.g. dashboard chips). */
export const TopbarSlotContext = createContext<HTMLElement | null>(null);
