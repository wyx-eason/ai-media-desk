import React from 'react';
import {AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {FONT_STACK, getOverlayTheme} from './theme';

export interface CustomVibeSceneProps {
  style?: string;
  title?: string;
  subtitle?: string;
  durationInFrames?: number;
  fps?: number;
  [key: string]: unknown;
}

/**
 * AGY 现场 Vibe Coding 定制动效热插拔槽位（默认占位实现）。
 * 当 overlay_render.py 渲染 `component: "CustomVibeScene"` 时，
 * 会临时用草稿目录下的 `assets/scenes/<id>.tsx` 替换本文件，渲染完自动还原。
 */
export const CustomVibeScene: React.FC<CustomVibeSceneProps> = ({
  style = 'minimal-dark',
  title = 'AGY Custom Vibe Scene',
  subtitle = '一次性创意炸场动效槽位',
}) => {
  const frame = useCurrentFrame();
  const {fps, durationInFrames} = useVideoConfig();
  const theme = getOverlayTheme(style);
  const enter = spring({frame, fps, config: theme.springConfig});
  const outro = interpolate(frame, [Math.max(10, durationInFrames - 10), durationInFrames], [1, 0], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });

  return (
    <AbsoluteFill
      style={{
        backgroundColor: 'transparent',
        fontFamily: FONT_STACK,
        justifyContent: 'center',
        alignItems: 'center',
      }}
    >
      <div
        style={{
          background: theme.cardBg,
          border: `3px solid ${theme.accent}`,
          borderRadius: 32,
          padding: '40px 56px',
          boxShadow: theme.shadow,
          opacity: enter * outro,
          transform: `scale(${interpolate(enter, [0, 1], [0.85, 1])})`,
          textAlign: 'center',
        }}
      >
        <div style={{fontSize: 48, fontWeight: 900, color: theme.textPrimary}}>{title}</div>
        <div style={{fontSize: 28, fontWeight: 700, color: theme.accent, marginTop: 14}}>{subtitle}</div>
      </div>
    </AbsoluteFill>
  );
};

export default CustomVibeScene;
