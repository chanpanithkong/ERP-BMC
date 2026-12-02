'use client';

import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { createContext, useContext, useEffect, useState } from 'react';

export type ThemeMode = 'light' | 'dark';
export type AccentName = 'emerald' | 'blue' | 'violet' | 'amber' | 'rose' | 'slate';
export type TextSize = 'sm' | 'md' | 'lg' | 'xl';

interface ThemeCtx {
  theme: ThemeMode;
  accent: AccentName;
  textSize: TextSize;
  setTheme: (t: ThemeMode) => void;
  setAccent: (a: AccentName) => void;
  setTextSize: (s: TextSize) => void;
}

const ThemeContext = createContext<ThemeCtx>({
  theme: 'light',
  accent: 'emerald',
  textSize: 'md',
  setTheme: () => {},
  setAccent: () => {},
  setTextSize: () => {},
});
export const useTheme = () => useContext(ThemeContext);

export function Providers({ children }: { children: React.ReactNode }) {
  const [queryClient] = useState(
    () =>
      new QueryClient({
        defaultOptions: { queries: { staleTime: 30_000, retry: 1 } },
      })
  );
  const [theme, setThemeState] = useState<ThemeMode>('light');
  const [accent, setAccentState] = useState<AccentName>('emerald');
  const [textSize, setTextSizeState] = useState<TextSize>('md');

  useEffect(() => {
    const t = (localStorage.getItem('sme_erp.theme') as ThemeMode) || 'light';
    const a = (localStorage.getItem('sme_erp.accent') as AccentName) || 'emerald';
    const s = (localStorage.getItem('sme_erp.text') as TextSize) || 'md';
    setThemeState(t);
    setAccentState(a);
    setTextSizeState(s);
    document.documentElement.dataset.theme = t;
    document.documentElement.classList.toggle('dark', t === 'dark');
    if (a === 'emerald') document.documentElement.removeAttribute('data-accent');
    else document.documentElement.dataset.accent = a;
    if (s === 'md') document.documentElement.removeAttribute('data-text');
    else document.documentElement.dataset.text = s;
  }, []);

  const setTheme = (t: ThemeMode) => {
    setThemeState(t);
    document.documentElement.dataset.theme = t;
    document.documentElement.classList.toggle('dark', t === 'dark');
    localStorage.setItem('sme_erp.theme', t);
  };

  const setAccent = (a: AccentName) => {
    setAccentState(a);
    if (a === 'emerald') document.documentElement.removeAttribute('data-accent');
    else document.documentElement.dataset.accent = a;
    localStorage.setItem('sme_erp.accent', a);
  };

  const setTextSize = (s: TextSize) => {
    setTextSizeState(s);
    if (s === 'md') document.documentElement.removeAttribute('data-text');
    else document.documentElement.dataset.text = s;
    localStorage.setItem('sme_erp.text', s);
  };

  return (
    <ThemeContext.Provider value={{ theme, accent, textSize, setTheme, setAccent, setTextSize }}>
      <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
    </ThemeContext.Provider>
  );
}
