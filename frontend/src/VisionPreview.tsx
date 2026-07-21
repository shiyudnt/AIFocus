import { useEffect, useRef } from 'react';
import { Alert, Box, Chip, Typography } from '@mui/material';
import { CenterFocusStrongOutlined, VideocamOutlined } from '@mui/icons-material';
import type { VisionClientStatus } from './useVisionTracker';

const chipColor: Record<VisionClientStatus, 'default' | 'success' | 'warning' | 'error' | 'info'> = {
  disabled: 'default',
  initializing: 'info',
  attentive: 'success',
  looking_away: 'warning',
  no_face: 'warning',
  error: 'error',
};

export function VisionPreview({ stream, status, message }: { stream: MediaStream | null; status: VisionClientStatus; message: string }) {
  const videoRef = useRef<HTMLVideoElement>(null);

  useEffect(() => {
    if (videoRef.current) videoRef.current.srcObject = stream;
    return () => { if (videoRef.current) videoRef.current.srcObject = null; };
  }, [stream]);

  return (
    <Box>
      <Box display="flex" alignItems="center" justifyContent="space-between" gap={2} mb={1.25}>
        <Box display="flex" alignItems="center" gap={1} minWidth={0}>
          <CenterFocusStrongOutlined color="action" />
          <Typography variant="body2" color="text.secondary">{message}</Typography>
        </Box>
        <Chip size="small" color={chipColor[status]} label={status === 'attentive' ? '朝向屏幕' : status === 'looking_away' ? '视线偏离' : status === 'no_face' ? '未检测到人脸' : status === 'error' ? '不可用' : '启动中'} />
      </Box>
      {status === 'error' ? <Alert severity="error">{message}</Alert> : (
        <Box sx={{ width: '100%', maxWidth: 400, aspectRatio: '16 / 9', bgcolor: '#1f2328', borderRadius: 1, overflow: 'hidden', display: 'grid', placeItems: 'center' }}>
          {stream ? <Box component="video" ref={videoRef} autoPlay muted playsInline sx={{ width: '100%', height: '100%', objectFit: 'cover', transform: 'scaleX(-1)' }} /> : <VideocamOutlined sx={{ color: '#b6bcc4', fontSize: 36 }} />}
        </Box>
      )}
    </Box>
  );
}
