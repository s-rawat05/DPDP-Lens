import { useEffect } from 'react';

/** Sets <html lang> and the tab title while the public page is open; restores them after. */
export function useDocumentMeta(lang: string, title: string | null): void {
  useEffect(() => {
    const prev = document.documentElement.lang;
    document.documentElement.lang = lang;
    return () => {
      document.documentElement.lang = prev;
    };
  }, [lang]);

  useEffect(() => {
    if (!title) return undefined;
    const prev = document.title;
    document.title = title;
    return () => {
      document.title = prev;
    };
  }, [title]);
}
