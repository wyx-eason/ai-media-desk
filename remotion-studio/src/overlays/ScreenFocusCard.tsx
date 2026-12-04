import React from 'react';
import {AbsoluteFill, Img, interpolate, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import {computePhysicalMotion, FONT_STACK, getOverlayTheme} from './theme';

export interface FocusBox {
  x: number; // 0..1
  y: number; // 0..1
  w: number; // 0..1
  h: number; // 0..1
}

export interface ScreenFocusCardProps {
  style?: string;
  mediaSrc?: string;
  windowTitle?: string;
  badge?: string;
  caption?: string;
  focusBox?: FocusBox;
  zoomTo?: number;
  durationInFrames?: number;
  fps?: number;
}

const resolveSrc = (src?: string): string => {
  if (!src) return '';
  if (src.startsWith('http://') || src.startsWith('https://') || src.startsWith('data:')) {
    return src;
  }
  return staticFile(src.replace(/^\/+/, ''));
};

export const ScreenFocusCard: React.FC<ScreenFocusCardProps> = ({
  style = 'studio-light',
  mediaSrc = '',
  windowTitle = 'Media Desk V2 · 实操界面',
  badge = '局部聚焦',
  caption = '精准裁切放大核心操作区，告别小字全屏录屏',
  focusBox = {x: 0.14, y: 0.18, w: 0.72, h: 0.46},
  zoomTo = 1.42,
}) => {
  const frame = useCurrentFrame();
  const {fps, durationInFrames} = useVideoConfig();
  const theme = getOverlayTheme(style);
  const motion = computePhysicalMotion(frame, fps, durationInFrames, theme);

  // 停稳后向 focusBox 中心平滑放大推进
  const centerX = Math.min(0.88, Math.max(0.12, focusBox.x + focusBox.w / 2));
  const centerY = Math.min(0.88, Math.max(0.12, focusBox.y + focusBox.h / 2));
  const targetZoom = Math.min(2.2, Math.max(1.05, zoomTo));
  const currentZoom = interpolate(motion.actionSpring, [0, 1], [1.0, targetZoom]);

  const boxOpacity = interpolate(motion.actionSpring, [0.15, 0.85], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });
  const resolved = resolveSrc(mediaSrc);

  return (
    <AbsoluteFill
      style={{
        backgroundColor: 'transparent',
        fontFamily: FONT_STACK,
        pointerEvents: 'none',
      }}
    >
      <div
        style={{
          position: 'absolute',
          top: 175,
          left: 56,
          right: 56,
          opacity: motion.opacity,
          transform: `translateY(${motion.translateY}px) scale(${motion.scale})`,
        }}
      >
        {/* 柔和悬浮背板卡片（借鉴悬浮浅灰/极简暗黑工作室风） */}
        <div
          style={{
            background: theme.cardBg,
            borderRadius: 30,
            border: `2px solid ${theme.cardBorder}`,
            boxShadow: theme.shadow,
            padding: 20,
          }}
        >
          {/* 顶栏：macOS 三色点 + 标题 + 聚焦徽章 */}
          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              marginBottom: 14,
              padding: '2px 6px',
            }}
          >
            <div style={{display: 'flex', alignItems: 'center', gap: 10}}>
              <div style={{display: 'flex', gap: 8}}>
                <span style={{width: 14, height: 14, borderRadius: 999, background: '#EF4444'}} />
                <span style={{width: 14, height: 14, borderRadius: 999, background: '#F59E0B'}} />
                <span style={{width: 14, height: 14, borderRadius: 999, background: '#10B981'}} />
              </div>
              <span
                style={{
                  color: theme.textSecondary,
                  fontSize: 24,
                  fontWeight: 700,
                  marginLeft: 6,
                }}
              >
                {windowTitle}
              </span>
            </div>
            <div
              style={{
                background: theme.accentSoft,
                color: theme.accent,
                fontSize: 22,
                fontWeight: 800,
                padding: '6px 18px',
                borderRadius: 999,
                border: `1.5px solid ${theme.accent}`,
              }}
            >
              {badge}
            </div>
          </div>

          {/* 局部放大裁切舞台 */}
          <div
            style={{
              position: 'relative',
              width: '100%',
              aspectRatio: '16 / 10',
              borderRadius: 20,
              overflow: 'hidden',
              background: theme.surfaceAlt,
              border: `1.5px solid ${theme.cardBorder}`,
            }}
          >
            <div
              style={{
                width: '100%',
                height: '100%',
                position: 'relative',
                transformOrigin: `${centerX * 100}% ${centerY * 100}%`,
                transform: `scale(${currentZoom})`,
              }}
            >
              {resolved ? (
                <Img
                  src={resolved}
                  style={{width: '100%', height: '100%', objectFit: 'cover'}}
                />
              ) : (
                <div
                  style={{
                    width: '100%',
                    height: '100%',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    color: theme.textSecondary,
                    fontSize: 28,
                    fontWeight: 700,
                  }}
                >
                  Screen Focus Stage
                </div>
              )}

              {/* 虚线聚焦框（锁定核心区域） */}
              <div
                style={{
                  position: 'absolute',
                  left: `${focusBox.x * 100}%`,
                  top: `${focusBox.y * 100}%`,
                  width: `${focusBox.w * 100}%`,
                  height: `${focusBox.h * 100}%`,
                  borderRadius: 14,
                  border: `4px dashed ${theme.accent}`,
                  boxShadow: '0 0 0 9999px rgba(15, 23, 42, 0.24)',
                  opacity: boxOpacity,
                }}
              />
            </div>
          </div>

          {/* 底部重点说明条 */}
          {caption && (
            <div
              style={{
                marginTop: 16,
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                gap: 12,
                padding: '6px 8px 2px',
              }}
            >
              <div
                style={{
                  color: theme.textPrimary,
                  fontSize: 30,
                  fontWeight: 800,
                  lineHeight: 1.35,
                }}
              >
                {caption}
              </div>
              <div
                style={{
                  color: theme.accent,
                  fontSize: 24,
                  fontWeight: 800,
                  whiteSpace: 'nowrap',
                }}
              >
                {currentZoom.toFixed(2)}x
              </div>
            </div>
          )}
        </div>
      </div>
    </AbsoluteFill>
  );
};
