import {interpolate, spring} from 'remotion';

export type VisualStyleId = 'studio-light' | 'minimal-dark';

export interface OverlayTheme {
  id: VisualStyleId;
  surface: string;
  surfaceAlt: string;
  cardBg: string;
  cardBorder: string;
  textPrimary: string;
  textSecondary: string;
  accent: string;
  accentSoft: string;
  highlight: string;
  highlightBg: string;
  shadow: string;
  anticipationFrames: number;
  springConfig: {damping: number; stiffness: number; mass: number};
  settleFrames: number;
  outroFrames: number;
}

export const OVERLAY_THEMES: Record<VisualStyleId, OverlayTheme> = {
  'studio-light': {
    id: 'studio-light',
    surface: '#F4F5F7',
    surfaceAlt: '#E9ECF2',
    cardBg: '#FFFFFF',
    cardBorder: 'rgba(15, 23, 42, 0.12)',
    textPrimary: '#0F172A',
    textSecondary: '#475569',
    accent: '#2563EB',
    accentSoft: 'rgba(37, 99, 235, 0.14)',
    highlight: '#F59E0B',
    highlightBg: 'rgba(253, 224, 71, 0.50)',
    shadow: '0 28px 68px rgba(15, 23, 42, 0.24)',
    anticipationFrames: 4,
    springConfig: {damping: 13, stiffness: 195, mass: 0.72},
    settleFrames: 6,
    outroFrames: 9,
  },
  'minimal-dark': {
    id: 'minimal-dark',
    surface: '#0B0F17',
    surfaceAlt: '#111827',
    cardBg: '#161E2E',
    cardBorder: 'rgba(148, 163, 184, 0.28)',
    textPrimary: '#F8FAFC',
    textSecondary: '#94A3B8',
    accent: '#38BDF8',
    accentSoft: 'rgba(56, 189, 248, 0.18)',
    highlight: '#FACC15',
    highlightBg: 'rgba(250, 204, 21, 0.30)',
    shadow: '0 32px 76px rgba(0, 0, 0, 0.58)',
    anticipationFrames: 4,
    springConfig: {damping: 12, stiffness: 210, mass: 0.68},
    settleFrames: 6,
    outroFrames: 9,
  },
};

export const getOverlayTheme = (style?: string): OverlayTheme => {
  if (style === 'minimal-dark') return OVERLAY_THEMES['minimal-dark'];
  return OVERLAY_THEMES['studio-light'];
};

export const FONT_STACK =
  '"PingFang SC", "Microsoft YaHei", "Noto Sans SC", -apple-system, BlinkMacSystemFont, sans-serif';

/**
 * 严格遵循 Media Desk V2 动效物理合同：
 * 1) 预备（Anticipation, 0..anticipationFrames）：微小蓄力下沉与压缩
 * 2) 回弹（Overshoot）：低阻尼弹簧弹出并轻微过冲回落至 1.0
 * 3) 停稳（Settle）：返回 actionProgress 供后续聚焦/划线在完全停稳后再启动
 * 4) 退场（Outro）：末 outroFrames 平滑收束
 */
export const computePhysicalMotion = (
  frame: number,
  fps: number,
  durationInFrames: number,
  theme: OverlayTheme,
) => {
  const ant = theme.anticipationFrames;
  const outroStart = Math.max(ant + 12, durationInFrames - theme.outroFrames);

  // 预备阶段微小蓄力
  const anticipationScale =
    frame < ant
      ? interpolate(frame, [0, ant], [0.92, 0.88], {extrapolateRight: 'clamp'})
      : 1;
  const anticipationY =
    frame < ant
      ? interpolate(frame, [0, ant], [56, 68], {extrapolateRight: 'clamp'})
      : 0;

  // 主弹簧弹出（带回弹过冲）
  const enterSpring =
    frame < ant
      ? 0
      : spring({
          frame: frame - ant,
          fps,
          config: theme.springConfig,
        });

  const outroProgress = interpolate(frame, [outroStart, durationInFrames], [1, 0], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });

  const opacity =
    frame < ant
      ? interpolate(frame, [0, ant], [0, 0.82], {extrapolateRight: 'clamp'})
      : Math.min(1, enterSpring * 1.15) * outroProgress;

  const scale =
    frame < ant
      ? anticipationScale
      : interpolate(enterSpring, [0, 1], [0.88, 1.0]) * interpolate(outroProgress, [0, 1], [0.95, 1.0]);

  const translateY =
    frame < ant
      ? anticipationY
      : interpolate(enterSpring, [0, 1], [68, 0]) + interpolate(outroProgress, [0, 1], [24, 0]);

  // 停稳后才启动二级动作（如局部缩放推进 / 荧光笔划线）
  const actionStartFrame = ant + 14 + theme.settleFrames;
  const actionSpring =
    frame < actionStartFrame
      ? 0
      : spring({
          frame: frame - actionStartFrame,
          fps,
          config: {damping: 18, stiffness: 120, mass: 0.9},
        });

  return {
    opacity,
    scale,
    translateY,
    actionSpring,
    actionStartFrame,
  };
};
