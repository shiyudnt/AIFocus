import { useCallback, useEffect, useRef, useState } from 'react';
import {
  Alert, Box, Button, Checkbox, Chip, CircularProgress, FormControlLabel, InputAdornment,
  Divider, LinearProgress, Paper, Snackbar, Switch, TextField, Tooltip, Typography,
} from '@mui/material';
import {
  CheckCircleOutline, DarkModeOutlined, KeyOutlined, LockOutlined, PlayArrowRounded, SettingsOutlined,
  StopRounded, TimerOutlined, TrackChangesOutlined, VideocamOutlined, VisibilityOutlined,
} from '@mui/icons-material';
import { api, type FocusState, type SessionState, type Settings } from './api';
import { styles } from './App.styles';
import { VisionPreview } from './VisionPreview';
import { useVisionTracker, type VisionClientStatus } from './useVisionTracker';

const EMPTY_STATE: SessionState = {
  active: false,
  completed: false,
  goal: '',
  target_seconds: 0,
  attention_score: 50,
  focus_streak_seconds: 0,
  focused_seconds: 0,
  distracting_seconds: 0,
  elapsed_seconds: 0,
  application: '等待开始',
  title: '',
  state: 'neutral',
  reason: '等待开始',
  reminder_id: 0,
  vision_enabled: false,
  vision_status: 'disabled',
};

const stateMeta: Record<FocusState, { label: string; color: 'success' | 'warning' | 'error' | 'default'; hex: string }> = {
  focused: { label: '专注', color: 'success', hex: '#14804a' },
  distracting: { label: '可能分心', color: 'error', hex: '#c4312b' },
  neutral: { label: '待判断', color: 'warning', hex: '#a15c00' },
  away: { label: '暂时离开', color: 'default', hex: '#6b7078' },
};

function formatTime(value: number) {
  const total = Math.max(0, Math.floor(Number.isFinite(value) ? value : 0));
  const hours = Math.floor(total / 3600);
  const minutes = Math.floor((total % 3600) / 60);
  const seconds = total % 60;
  const pair = (part: number) => String(part).padStart(2, '0');
  return hours ? `${pair(hours)}:${pair(minutes)}:${pair(seconds)}` : `${pair(minutes)}:${pair(seconds)}`;
}

type Notice = { severity: 'success' | 'error' | 'info' | 'warning'; message: string };

export function App({ themeMode, onThemeModeChange }: { themeMode: 'light' | 'dark'; onThemeModeChange: (mode: 'light' | 'dark') => void }) {
  const [page, setPage] = useState<'focus' | 'settings'>('focus');
  const [state, setState] = useState<SessionState>(EMPTY_STATE);
  const [settings, setSettings] = useState<Settings | null>(null);
  const [goal, setGoal] = useState('完成当前编程任务');
  const [duration, setDuration] = useState('25');
  const [delay, setDelay] = useState('30');
  const [saveHistory, setSaveHistory] = useState(true);
  const [visionEnabled, setVisionEnabled] = useState(false);
  const [visionSaving, setVisionSaving] = useState(false);
  const [themeSaving, setThemeSaving] = useState(false);
  const [apiKey, setApiKey] = useState('');
  const [sessionBusy, setSessionBusy] = useState(false);
  const [credentialBusy, setCredentialBusy] = useState(false);
  const [settingsStatus, setSettingsStatus] = useState<Notice | null>(null);
  const [notice, setNotice] = useState<Notice | null>(null);
  const [backendOnline, setBackendOnline] = useState(true);
  const reminderRef = useRef(0);
  const completedRef = useRef(false);
  const visionReportBusyRef = useRef(false);

  const showNotice = useCallback((message: string, severity: Notice['severity'] = 'info') => {
    setNotice({ message, severity });
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    api.settings(controller.signal).then((value) => {
      setSettings(value);
      setGoal(value.goal || '完成当前编程任务');
      setDuration(String(value.duration));
      setDelay(String(value.delay));
      setSaveHistory(value.save_history);
      setVisionEnabled(value.vision_enabled);
      onThemeModeChange(value.theme_mode);
    }).catch((error) => {
      if (error instanceof DOMException && error.name === 'AbortError') return;
      showNotice((error as Error).message, 'error');
    });
    return () => controller.abort();
  }, [onThemeModeChange, showNotice]);

  const reportVisionStatus = useCallback((status: Exclude<VisionClientStatus, 'disabled'>) => {
    if (visionReportBusyRef.current) return;
    visionReportBusyRef.current = true;
    void api.reportVisionStatus(status).catch(() => {
      // The normal state poll owns backend connectivity messaging.
    }).finally(() => { visionReportBusyRef.current = false; });
  }, []);

  const vision = useVisionTracker(visionEnabled, reportVisionStatus);

  useEffect(() => {
    let disposed = false;
    let timer = 0;
    let failures = 0;
    let activeController: AbortController | null = null;

    const poll = async () => {
      activeController = new AbortController();
      try {
        const next = await api.state(activeController.signal);
        if (disposed) return;
        failures = 0;
        setBackendOnline(true);
        setState(next);

        if (next.reminder_id > reminderRef.current) {
          reminderRef.current = next.reminder_id;
          showNotice(`注意力可能偏离：${next.reason}`, 'warning');
          if ('Notification' in window && Notification.permission === 'granted') {
            new Notification('AI Focus Assistant', { body: `回到目标：${next.goal}` });
          }
        }
        if (next.completed && !completedRef.current) showNotice('本次专注目标已完成', 'success');
        completedRef.current = next.completed;
      } catch (error) {
        if (disposed || (error instanceof DOMException && error.name === 'AbortError')) return;
        failures += 1;
        if (failures >= 3) setBackendOnline(false);
      } finally {
        if (!disposed) timer = window.setTimeout(poll, 1000);
      }
    };
    void poll();
    return () => {
      disposed = true;
      window.clearTimeout(timer);
      activeController?.abort();
    };
  }, [showNotice]);

  const start = async () => {
    const durationValue = Number(duration);
    const delayValue = Number(delay);
    if (!goal.trim()) return showNotice('请输入本次目标', 'error');
    if (!Number.isInteger(durationValue) || durationValue < 1 || durationValue > 240) return showNotice('时长应为 1 至 240 分钟的整数', 'error');
    if (!Number.isInteger(delayValue) || delayValue < 10 || delayValue > 600) return showNotice('提醒延迟应为 10 至 600 秒的整数', 'error');

    setSessionBusy(true);
    try {
      if ('Notification' in window && Notification.permission === 'default') void Notification.requestPermission();
      completedRef.current = false;
      setState(await api.start({ goal: goal.trim(), duration: durationValue, delay: delayValue, save_history: saveHistory }));
    } catch (error) {
      const message = (error as Error).message;
      showNotice(message, 'error');
      if (message.includes('设置') || message.includes('密钥')) setPage('settings');
    } finally {
      setSessionBusy(false);
    }
  };

  const stop = async () => {
    setSessionBusy(true);
    try { setState(await api.stop()); }
    catch (error) { showNotice((error as Error).message, 'error'); }
    finally { setSessionBusy(false); }
  };

  const saveKey = async () => {
    if (!apiKey.trim()) {
      setSettingsStatus({ severity: 'error', message: '请输入 API 密钥' });
      return;
    }
    setCredentialBusy(true);
    setSettingsStatus({ severity: 'info', message: '正在加密保存并检查模型...' });
    try {
      const result = await api.saveApiKey(apiKey.trim());
      setApiKey('');
      setSettings((current) => current ? { ...current, api_key_configured: result.configured } : current);
      setSettingsStatus({ severity: result.available ? 'success' : 'warning', message: result.available ? result.message : `密钥已保存，但模型暂不可用：${result.message}` });
    } catch (error) {
      setSettingsStatus({ severity: 'error', message: (error as Error).message });
    } finally {
      setCredentialBusy(false);
    }
  };

  const checkKey = async () => {
    setCredentialBusy(true);
    setSettingsStatus({ severity: 'info', message: '正在检查模型...' });
    try {
      const result = await api.checkApiKey();
      setSettingsStatus({ severity: 'success', message: result.message });
    } catch (error) {
      setSettingsStatus({ severity: 'error', message: (error as Error).message });
    } finally {
      setCredentialBusy(false);
    }
  };

  const toggleVision = async (enabled: boolean) => {
    setVisionSaving(true);
    try {
      const result = await api.setVisionEnabled(enabled);
      setVisionEnabled(result.vision_enabled);
      setSettings((current) => current ? { ...current, vision_enabled: result.vision_enabled, vision_status: result.vision_status } : current);
      showNotice(enabled ? '已开启本地视线与动作检测' : '已关闭摄像头检测', 'success');
    } catch (error) {
      showNotice((error as Error).message, 'error');
    } finally {
      setVisionSaving(false);
    }
  };

  const toggleTheme = async (mode: 'light' | 'dark') => {
    setThemeSaving(true);
    try {
      const result = await api.setThemeMode(mode);
      onThemeModeChange(result.theme_mode);
    } catch (error) {
      showNotice((error as Error).message, 'error');
    } finally {
      setThemeSaving(false);
    }
  };

  const meta = stateMeta[state.state];
  const progress = Math.min(100, (state.focus_streak_seconds / Math.max(1, state.target_seconds || 1500)) * 100);
  const metrics = [
    ['专注评分', String(Math.round(state.attention_score))],
    ['连续专注', formatTime(state.focus_streak_seconds)],
    ['总计专注', formatTime(state.focused_seconds)],
    ['总计分心', formatTime(state.distracting_seconds)],
    ['总时长', formatTime(state.elapsed_seconds)],
  ];

  return (
    <Box sx={styles.shell}>
      <Paper component="aside" square sx={styles.sidebar}>
        <Box sx={styles.brand}>
          <Box sx={styles.brandMark}><TrackChangesOutlined fontSize="small" /></Box>
          <Box><Typography fontWeight={700}>AI Focus</Typography><Typography variant="caption" color="text.secondary">专注助手</Typography></Box>
        </Box>
        <Box component="nav" aria-label="主导航" sx={styles.nav}>
          <Button startIcon={<TimerOutlined />} color={page === 'focus' ? 'primary' : 'inherit'} variant={page === 'focus' ? 'contained' : 'text'} sx={styles.navButton} onClick={() => setPage('focus')}>专注</Button>
          <Button startIcon={<SettingsOutlined />} color={page === 'settings' ? 'primary' : 'inherit'} variant={page === 'settings' ? 'contained' : 'text'} sx={styles.navButton} onClick={() => setPage('settings')}>设置</Button>
        </Box>
        <Box sx={styles.privacy}><LockOutlined fontSize="small" /><Typography variant="caption">密钥由 Windows 加密保存。窗口标题仅发送至 DeepSeek。</Typography></Box>
      </Paper>

      <Box component="main" sx={styles.main}>
        {!backendOnline && <Alert severity="error" sx={{ mb: 2 }}>本地服务连接中断，正在自动重连</Alert>}
        {page === 'focus' ? (
          <Box sx={styles.page}>
            <Box component="header" sx={styles.pageHeader}>
              <Box><Typography component="h1" variant="h1">专注会话</Typography><Typography variant="body2" color="text.secondary">由 DeepSeek 判断当前窗口是否服务于目标</Typography></Box>
              <Box display="flex" gap={1} flexWrap="wrap" justifyContent="flex-end">
                {visionEnabled && <Chip size="small" variant="outlined" icon={<VideocamOutlined />} color={vision.status === 'attentive' ? 'success' : vision.status === 'error' ? 'error' : 'warning'} label={vision.status === 'attentive' ? '视觉正常' : vision.status === 'initializing' ? '视觉启动中' : vision.status === 'error' ? '视觉不可用' : '视觉偏离'} />}
                <Chip size="small" variant="outlined" color={state.active ? meta.color : 'default'} label={state.active ? meta.label : state.completed ? '已完成' : '未开始'} />
              </Box>
            </Box>

            <Paper component="section" sx={styles.panel}>
              <Box sx={styles.formGrid}>
                <TextField required label="本次目标" value={goal} onChange={(event) => setGoal(event.target.value)} disabled={state.active} inputProps={{ maxLength: 200 }} />
                <TextField label="时长（分钟）" type="number" value={duration} onChange={(event) => setDuration(event.target.value)} disabled={state.active} inputProps={{ min: 1, max: 240, step: 1 }} />
                <TextField label="分心提醒（秒）" type="number" value={delay} onChange={(event) => setDelay(event.target.value)} disabled={state.active} inputProps={{ min: 10, max: 600, step: 1 }} />
                {state.active ? (
                  <Button variant="contained" color="error" startIcon={sessionBusy ? <CircularProgress size={17} color="inherit" /> : <StopRounded />} onClick={stop} disabled={sessionBusy}>结束</Button>
                ) : (
                  <Button variant="contained" startIcon={sessionBusy ? <CircularProgress size={17} color="inherit" /> : <PlayArrowRounded />} onClick={start} disabled={sessionBusy}>开始专注</Button>
                )}
              </Box>
              <FormControlLabel sx={{ mt: 1 }} control={<Checkbox checked={saveHistory} onChange={(event) => setSaveHistory(event.target.checked)} disabled={state.active} />} label={<Typography variant="body2">保存匿名化分析结果</Typography>} />
            </Paper>

            <Paper component="section" aria-label="会话统计" sx={styles.metrics}>
              {metrics.map(([label, value]) => <Box key={label} sx={styles.metric}><Typography variant="caption" color="text.secondary">{label}</Typography><Typography sx={styles.metricValue}>{value}</Typography></Box>)}
            </Paper>

            <Paper component="section" sx={styles.panel}>
              <Box display="flex" justifyContent="space-between" gap={2} mb={1}><Typography variant="h2">连续专注轨道</Typography><Typography variant="body2" sx={{ fontVariantNumeric: 'tabular-nums' }}>{formatTime(state.focus_streak_seconds)}</Typography></Box>
              <LinearProgress variant="determinate" color="success" value={progress} aria-label="连续专注进度" sx={{ height: 8, borderRadius: 1, bgcolor: 'action.hover' }} />
            </Paper>

            <Paper component="section" sx={styles.panel}>
              <Box sx={styles.observation}>
                <Box sx={{ width: 5, minHeight: 80, borderRadius: 1, bgcolor: meta.hex }} />
                <Box sx={styles.observationBody}>
                  <Typography variant="h2">{state.application}</Typography>
                  <Typography mt={0.5}>{state.title || '暂无窗口标题'}</Typography>
                  <Typography variant="body2" color="text.secondary" mt={1.25}>{state.reason}</Typography>
                </Box>
                <Tooltip title="当前观察"><VisibilityOutlined color="action" fontSize="small" /></Tooltip>
              </Box>
            </Paper>
          </Box>
        ) : (
          <Box sx={styles.page}>
            <Box component="header" sx={styles.pageHeader}><Box><Typography component="h1" variant="h1">设置</Typography><Typography variant="body2" color="text.secondary">管理云端判断服务和本地凭据</Typography></Box></Box>
            <Paper component="section" sx={styles.panel}>
              <Box sx={styles.settingsForm}>
                <Box sx={styles.modelRow}><Box><Typography fontWeight={650}>判断模型</Typography><Typography variant="body2" color="text.secondary">固定模型，不可修改</Typography></Box><Typography fontWeight={650}>deepseek-v4-flash</Typography></Box>
                <TextField
                  label="DeepSeek API 密钥"
                  type="password"
                  value={apiKey}
                  onChange={(event) => setApiKey(event.target.value)}
                  autoComplete="new-password"
                  placeholder={settings?.api_key_configured ? '已配置，输入新密钥可替换' : 'sk-...'}
                  helperText="保存后由 Windows DPAPI 加密，页面不会再次显示密钥。"
                  InputProps={{ startAdornment: <InputAdornment position="start"><KeyOutlined fontSize="small" /></InputAdornment> }}
                />
                <Box display="flex" gap={1.5} flexWrap="wrap">
                  <Button variant="contained" startIcon={credentialBusy ? <CircularProgress size={17} color="inherit" /> : <LockOutlined />} onClick={saveKey} disabled={credentialBusy}>保存并检查</Button>
                  {settings?.api_key_configured && <Button variant="outlined" startIcon={<CheckCircleOutline />} onClick={checkKey} disabled={credentialBusy}>检查已保存密钥</Button>}
                </Box>
                {settingsStatus && <Alert severity={settingsStatus.severity}>{settingsStatus.message}</Alert>}
                <Divider />
                <Box display="flex" justifyContent="space-between" alignItems="flex-start" gap={2}>
                  <Box>
                    <Typography fontWeight={650}>视线与动作检测</Typography>
                    <Typography variant="body2" color="text.secondary">本地识别人脸朝向、视线偏离和离开座位，画面不会上传。</Typography>
                  </Box>
                  <Switch checked={visionEnabled} disabled={visionSaving} onChange={(event) => void toggleVision(event.target.checked)} slotProps={{ input: { 'aria-label': '开启视线与动作检测' } }} />
                </Box>
                {visionEnabled && <VisionPreview stream={vision.stream} status={vision.status} message={vision.message} />}
                <Divider />
                <Box display="flex" justifyContent="space-between" alignItems="center" gap={2}>
                  <Box display="flex" alignItems="flex-start" gap={1.25}>
                    <DarkModeOutlined color="action" />
                    <Box>
                      <Typography fontWeight={650}>深色模式</Typography>
                      <Typography variant="body2" color="text.secondary">降低暗光环境下的界面亮度。</Typography>
                    </Box>
                  </Box>
                  <Switch checked={themeMode === 'dark'} disabled={themeSaving} onChange={(event) => void toggleTheme(event.target.checked ? 'dark' : 'light')} slotProps={{ input: { 'aria-label': '开启深色模式' } }} />
                </Box>
              </Box>
            </Paper>
          </Box>
        )}
      </Box>

      <Snackbar open={Boolean(notice)} autoHideDuration={5000} onClose={() => setNotice(null)} anchorOrigin={{ vertical: 'top', horizontal: 'right' }}>
        {notice ? <Alert severity={notice.severity} variant="filled" onClose={() => setNotice(null)}>{notice.message}</Alert> : undefined}
      </Snackbar>
    </Box>
  );
}
