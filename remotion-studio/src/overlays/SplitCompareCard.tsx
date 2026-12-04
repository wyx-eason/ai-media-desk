import React from 'react';
import {AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig} from 'remotion';
import {computePhysicalMotion, FONT_STACK, getOverlayTheme} from './theme';

export interface SplitCompareCardProps {
  style?: string;
  badge?: string;
  leftTitle?: string;
  leftMetric?: string;
  leftPoints?: string[];
  rightTitle?: string;
  rightMetric?: string;
  rightPoints?: string[];
  durationInFrames?: number;
  fps?: number;
}

export const SplitCompareCard: React.FC<SplitCompareCardProps> = ({
  style = 'studio-light',
  badge = '效率实测对比',
  leftTitle = '传统点鼠标 / 盲剪',
  leftMetric = '45 分钟+',
  leftPoints = ['反复拖时间轴切气口', '全屏录屏字小看不清', '改风格要整条重做'],
  rightTitle = 'Media Desk V2',
  rightMetric = '1 秒出多轨',
  rightPoints = ['分镜板试听 + 一键换风格', '悬浮放大卡片 + UI 音效', '剪映 5.9 无损随时拉回'],
}) => {
  const frame = useCurrentFrame();
  const {fps, durationInFrames} = useVideoConfig();
  const theme = getOverlayTheme(style);
  const motion = computePhysicalMotion(frame, fps, durationInFrames, theme);

  // 右侧胜出卡在停稳后轻微强调浮起
  const rightLift = interpolate(motion.actionSpring, [0, 1], [0, -10]);
  const rightScale = interpolate(motion.actionSpring, [0, 1], [1.0, 1.03]);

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
          top: 220,
          left: 52,
          right: 52,
          opacity: motion.opacity,
          transform: `translateY(${motion.translateY}px) scale(${motion.scale})`,
        }}
      >
        {/* 顶部标签 */}
        <div style={{display: 'flex', justifyContent: 'center', marginBottom: 18}}>
          <div
            style={{
              background: theme.cardBg,
              color: theme.accent,
              border: `2px solid ${theme.accent}`,
              borderRadius: 999,
              padding: '8px 26px',
              fontSize: 26,
              fontWeight: 800,
              boxShadow: theme.shadow,
            }}
          >
            {badge}
          </div>
        </div>

        {/* 双卡并列对比 */}
        <div style={{display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 22}}>
          {/* 左卡：改造前 */}
          <div
            style={{
              background: theme.cardBg,
              borderRadius: 26,
              border: `2px solid ${theme.cardBorder}`,
              boxShadow: theme.shadow,
              padding: '26px 24px',
              opacity: 0.92,
            }}
          >
            <div style={{fontSize: 26, fontWeight: 800, color: theme.textSecondary}}>{leftTitle}</div>
            <div style={{fontSize: 48, fontWeight: 900, color: theme.textPrimary, margin: '12px 0 18px'}}>
              {leftMetric}
            </div>
            <div style={{display: 'flex', flexDirection: 'column', gap: 12}}>
              {leftPoints.map((pt, i) => (
                <div key={i} style={{fontSize: 24, color: theme.textSecondary, fontWeight: 600, lineHeight: 1.4}}>
                  ✕ {pt}
                </div>
              ))}
            </div>
          </div>

          {/* 右卡：改造后（胜出高亮） */}
          <div
            style={{
              background: theme.cardBg,
              borderRadius: 26,
              border: `3.5px solid ${theme.accent}`,
              boxShadow: theme.shadow,
              padding: '26px 24px',
              transform: `translateY(${rightLift}px) scale(${rightScale})`,
            }}
          >
            <div style={{fontSize: 26, fontWeight: 800, color: theme.accent}}>{rightTitle}</div>
            <div style={{fontSize: 48, fontWeight: 900, color: theme.accent, margin: '12px 0 18px'}}>
              {rightMetric}
            </div>
            <div style={{display: 'flex', flexDirection: 'column', gap: 12}}>
              {rightPoints.map((pt, i) => (
                <div key={i} style={{fontSize: 24, color: theme.textPrimary, fontWeight: 700, lineHeight: 1.4}}>
                  ✓ {pt}
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </AbsoluteFill>
  );
};
