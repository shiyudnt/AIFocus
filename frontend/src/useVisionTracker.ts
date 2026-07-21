import { useEffect, useRef, useState } from 'react';
import type { FaceLandmarker, NormalizedLandmark } from '@mediapipe/tasks-vision';

export type VisionClientStatus = 'disabled' | 'initializing' | 'attentive' | 'looking_away' | 'no_face' | 'error';

const statusMessages: Record<VisionClientStatus, string> = {
  disabled: '未开启',
  initializing: '正在加载本地视觉模型',
  attentive: '已检测到面部朝向屏幕',
  looking_away: '检测到视线或头部偏离',
  no_face: '画面中未检测到人脸',
  error: '视觉检测不可用',
};

function eyeRatio(landmarks: NormalizedLandmark[], iris: number, cornerA: number, cornerB: number) {
  const left = Math.min(landmarks[cornerA].x, landmarks[cornerB].x);
  const right = Math.max(landmarks[cornerA].x, landmarks[cornerB].x);
  return (landmarks[iris].x - left) / Math.max(0.001, right - left);
}

function classifyFace(landmarks: NormalizedLandmark[]): Exclude<VisionClientStatus, 'disabled'> {
  const faceLeft = landmarks[234].x;
  const faceRight = landmarks[454].x;
  const faceWidth = Math.max(0.001, Math.abs(faceRight - faceLeft));
  const faceCenter = (faceLeft + faceRight) / 2;
  const headOffset = Math.abs(landmarks[1].x - faceCenter) / faceWidth;
  const leftEye = eyeRatio(landmarks, 468, 33, 133);
  const rightEye = eyeRatio(landmarks, 473, 362, 263);
  const gazeOffset = (Math.abs(leftEye - 0.5) + Math.abs(rightEye - 0.5)) / 2;
  return headOffset > 0.16 || gazeOffset > 0.22 ? 'looking_away' : 'attentive';
}

async function createLandmarker() {
  const { FaceLandmarker, FilesetResolver } = await import('@mediapipe/tasks-vision');
  const files = await FilesetResolver.forVisionTasks('/mediapipe/wasm');
  const options = {
    baseOptions: { modelAssetPath: '/models/face_landmarker.task', delegate: 'GPU' as const },
    runningMode: 'VIDEO' as const,
    numFaces: 1,
  };
  try {
    return await FaceLandmarker.createFromOptions(files, options);
  } catch {
    return FaceLandmarker.createFromOptions(files, {
      ...options,
      baseOptions: { ...options.baseOptions, delegate: 'CPU' as const },
    });
  }
}

export function useVisionTracker(
  enabled: boolean,
  reportStatus: (status: Exclude<VisionClientStatus, 'disabled'>) => void,
) {
  const [status, setStatus] = useState<VisionClientStatus>('disabled');
  const [message, setMessage] = useState(statusMessages.disabled);
  const [stream, setStream] = useState<MediaStream | null>(null);
  const reportRef = useRef(reportStatus);
  reportRef.current = reportStatus;

  useEffect(() => {
    if (!enabled) {
      setStatus('disabled');
      setMessage(statusMessages.disabled);
      setStream(null);
      return;
    }

    let disposed = false;
    let animationFrame = 0;
    let mediaStream: MediaStream | null = null;
    let landmarker: FaceLandmarker | null = null;
    const video = document.createElement('video');
    video.muted = true;
    video.playsInline = true;
    let lastDetectionAt = 0;
    let lastReportAt = 0;
    let lastStatus: VisionClientStatus = 'initializing';

    const update = (next: Exclude<VisionClientStatus, 'disabled'>, now = performance.now()) => {
      if (disposed) return;
      const changed = next !== lastStatus;
      if (changed) {
        lastStatus = next;
        setStatus(next);
        setMessage(statusMessages[next]);
      }
      if (next !== 'initializing' && (changed || now - lastReportAt >= 1000)) {
        lastReportAt = now;
        reportRef.current(next);
      }
    };

    const detect = (now: number) => {
      if (disposed || !landmarker) return;
      if (video.readyState >= HTMLMediaElement.HAVE_CURRENT_DATA && now - lastDetectionAt >= 150) {
        lastDetectionAt = now;
        const result = landmarker.detectForVideo(video, now);
        update(result.faceLandmarks.length ? classifyFace(result.faceLandmarks[0]) : 'no_face', now);
      }
      animationFrame = window.requestAnimationFrame(detect);
    };

    const start = async () => {
      setStatus('initializing');
      setMessage(statusMessages.initializing);
      reportRef.current('initializing');
      try {
        if (!navigator.mediaDevices?.getUserMedia) throw new Error('浏览器不支持摄像头访问');
        [landmarker, mediaStream] = await Promise.all([
          createLandmarker(),
          navigator.mediaDevices.getUserMedia({ video: { facingMode: 'user', width: { ideal: 640 }, height: { ideal: 360 } }, audio: false }),
        ]);
        if (disposed) {
          landmarker.close();
          mediaStream.getTracks().forEach((track) => track.stop());
          return;
        }
        video.srcObject = mediaStream;
        await video.play();
        setStream(mediaStream);
        animationFrame = window.requestAnimationFrame(detect);
      } catch (error) {
        if (disposed) return;
        const detail = error instanceof DOMException && error.name === 'NotAllowedError'
          ? '摄像头权限被拒绝，请在浏览器地址栏中允许访问'
          : (error as Error).message || statusMessages.error;
        setStatus('error');
        setMessage(detail);
        reportRef.current('error');
      }
    };

    void start();
    return () => {
      disposed = true;
      window.cancelAnimationFrame(animationFrame);
      video.pause();
      video.srcObject = null;
      mediaStream?.getTracks().forEach((track) => track.stop());
      landmarker?.close();
    };
  }, [enabled]);

  return { status, message, stream };
}
