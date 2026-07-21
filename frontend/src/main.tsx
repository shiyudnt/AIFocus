import { StrictMode, useCallback, useMemo, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { CssBaseline, ThemeProvider } from '@mui/material';
import { App } from './App';
import { createAppTheme } from './theme';

type ThemeMode = 'light' | 'dark';

function Root() {
  const [mode, setMode] = useState<ThemeMode>(() => localStorage.getItem('theme-mode') === 'dark' ? 'dark' : 'light');
  const theme = useMemo(() => createAppTheme(mode), [mode]);
  const changeMode = useCallback((next: ThemeMode) => {
    localStorage.setItem('theme-mode', next);
    document.documentElement.style.colorScheme = next;
    setMode(next);
  }, []);

  return (
    <ThemeProvider theme={theme}>
      <CssBaseline />
      <App themeMode={mode} onThemeModeChange={changeMode} />
    </ThemeProvider>
  );
}

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <Root />
  </StrictMode>,
);
