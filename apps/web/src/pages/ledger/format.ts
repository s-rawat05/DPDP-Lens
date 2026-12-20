/** Small display helpers shared by the admin screens. */

/** First characters of a SHA-256 version hash, enough to tell versions apart. */
export function shortHash(hash: string, length = 10): string {
  return hash.length > length ? hash.slice(0, length) : hash;
}

/** Class for mono-spaced identifiers (references, hashes, rule ids). */
export const monoCls = 'font-mono text-[12.5px] tracking-tight';
