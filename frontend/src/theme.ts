import { createTheme, type PaletteMode } from '@mui/material/styles';

export const createAppTheme = (mode: PaletteMode) => createTheme({
  palette: {
    mode,
    primary: mode === 'dark'
      ? { main: '#63a9e8', dark: '#3486cc', light: '#a8cef0' }
      : { main: '#0f6cbd', dark: '#0b4f8a', light: '#e7f1fb' },
    success: { main: mode === 'dark' ? '#54b982' : '#14804a' },
    warning: { main: mode === 'dark' ? '#e5a243' : '#a15c00' },
    error: { main: mode === 'dark' ? '#ef746d' : '#c4312b' },
    background: mode === 'dark'
      ? { default: '#111315', paper: '#1b1e22' }
      : { default: '#f6f7f8', paper: '#ffffff' },
    text: mode === 'dark'
      ? { primary: '#f0f2f4', secondary: '#abb1b8' }
      : { primary: '#202124', secondary: '#61666d' },
    divider: mode === 'dark' ? '#343a40' : '#e1e4e8',
  },
  shape: { borderRadius: 6 },
  typography: {
    fontFamily: '"Segoe UI", "Microsoft YaHei UI", sans-serif',
    h1: { fontSize: '1.75rem', lineHeight: 1.25, fontWeight: 650 },
    h2: { fontSize: '1.05rem', lineHeight: 1.4, fontWeight: 650 },
    button: { textTransform: 'none', fontWeight: 600 },
  },
  components: {
    MuiButton: { defaultProps: { disableElevation: true }, styleOverrides: { root: { minHeight: 38 } } },
    MuiPaper: { defaultProps: { elevation: 0 }, styleOverrides: { root: { backgroundImage: 'none' } } },
    MuiTextField: { defaultProps: { size: 'small' } },
    MuiAlert: { styleOverrides: { root: { alignItems: 'center' } } },
    MuiTooltip: { defaultProps: { arrow: true } },
  },
});
