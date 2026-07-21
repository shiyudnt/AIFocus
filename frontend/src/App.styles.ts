import type { SxProps, Theme } from '@mui/material/styles';

export const styles: Record<string, SxProps<Theme>> = {
  shell: {
    minHeight: '100vh',
    display: 'grid',
    gridTemplateColumns: '224px minmax(0, 1fr)',
    bgcolor: 'background.default',
    color: 'text.primary',
    '@media (max-width:760px)': { gridTemplateColumns: '1fr', gridTemplateRows: 'auto 1fr' },
  },
  sidebar: {
    minHeight: '100vh',
    bgcolor: 'background.paper',
    borderRight: 1,
    borderColor: 'divider',
    px: 1.5,
    py: 2.5,
    display: 'flex',
    flexDirection: 'column',
    gap: 3,
    '@media (max-width:760px)': {
      minHeight: 'auto', borderRight: 0, borderBottom: 1, borderColor: 'divider', px: 2, py: 1.25, gap: 1.25,
    },
  },
  brand: { display: 'flex', alignItems: 'center', gap: 1.25, px: 1 },
  brandMark: {
    width: 34, height: 34, borderRadius: 1, display: 'grid', placeItems: 'center', bgcolor: 'primary.main', color: '#fff', flex: '0 0 auto',
  },
  nav: { display: 'flex', flexDirection: 'column', gap: 0.5, '@media (max-width:760px)': { flexDirection: 'row' } },
  navButton: { justifyContent: 'flex-start', px: 1.25, flex: { xs: 1, sm: 'initial' } },
  privacy: { mt: 'auto', px: 1, display: 'flex', gap: 1, alignItems: 'flex-start', color: 'text.secondary', '@media (max-width:760px)': { display: 'none' } },
  main: { minWidth: 0, px: { xs: 2, sm: 3, md: 4 }, pt: { xs: 2.5, md: 3.5 }, pb: 5 },
  page: { width: '100%', maxWidth: 1180, mx: 'auto' },
  pageHeader: { display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 2, mb: 2.5 },
  panel: { border: 1, borderColor: 'divider', borderRadius: 1, p: { xs: 2, md: 2.5 }, mb: 1.75 },
  formGrid: {
    display: 'grid', gridTemplateColumns: 'minmax(260px, 1fr) 120px 150px auto', alignItems: 'start', gap: 1.5,
    '@media (max-width:960px)': { gridTemplateColumns: '1fr 1fr' },
    '@media (max-width:560px)': { gridTemplateColumns: '1fr' },
  },
  metrics: {
    display: 'grid', gridTemplateColumns: 'repeat(5, minmax(0, 1fr))', border: 1, borderColor: 'divider', borderRadius: 1, mb: 1.75, overflow: 'hidden',
    '@media (max-width:940px)': { gridTemplateColumns: 'repeat(2, 1fr)' },
    '@media (max-width:480px)': { gridTemplateColumns: '1fr' },
  },
  metric: {
    minHeight: 96, p: 2, display: 'flex', flexDirection: 'column', justifyContent: 'space-between', borderRight: 1, borderBottom: 0, borderColor: 'divider',
    '@media (max-width:940px)': { borderBottom: 1, borderBottomColor: 'divider' },
    '@media (max-width:480px)': { borderRight: 0, borderRightColor: 'divider' },
  },
  metricValue: { fontFamily: 'Bahnschrift, Consolas, monospace', fontSize: '1.5rem', lineHeight: 1.25, fontWeight: 600, fontVariantNumeric: 'tabular-nums' },
  observation: { display: 'grid', gridTemplateColumns: '5px minmax(0, 1fr) auto', gap: 1.75, alignItems: 'start' },
  observationBody: { minWidth: 0, overflowWrap: 'anywhere' },
  settingsForm: { width: '100%', maxWidth: 720, display: 'grid', gap: 2.25 },
  modelRow: { display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 2, pb: 2, borderBottom: 1, borderColor: 'divider' },
};
