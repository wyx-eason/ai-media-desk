import React from 'react';
import {AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig} from 'remotion';
import {computePhysicalMotion, FONT_STACK, getOverlayTheme} from './theme';

export interface DocHighlightCardProps {
  style?: string;
  windowTitle?: string;
  tag?: string;
  lines?: string[];
  highlight?: string;
  footerNote?: string;
  durationInFrames?: number;
  fps?: number;
}

export const DocHighlightCard: React.FC<DocHighlightCardProps> = ({
  style = 'studio-light',
  windowTitle = 'style_contract.md',
  tag = '核心协议',
  lines = [
    '1. 文件夹即工程：director_timeline.json 单一事实源',
    '2. 保留自然呼吸：只删口误重说与长卡壳',
    '3. 1 秒无损直出剪映 5.9 多轨草稿，随时拉回气口',
  ],
  highlight = '1 秒无损直出剪映 5.9 多轨草稿',
  footerNote = 'Media Desk V2 · 非破坏性导演协议',
}) => {
  const frame = useCurrentFrame();
  const {fps, durationInFrames} = useVideoConfig();
  const theme = getOverlayTheme(style);
  const motion = computePhysicalMotion(frame, fps, durationInFrames, theme);

  // 停稳后从左到右刷出荧光笔高亮
  const brushWidthPct = interpolate(motion.actionSpring, [0, 1], [0, 100], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });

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
          top: 210,
          left: 62,
          right: 62,
          opacity: motion.opacity,
          transform: `translateY(${motion.translateY}px) scale(${motion.scale})`,
        }}
      >
        <div
          style={{
            background: theme.cardBg,
            borderRadius: 28,
            border: `2px solid ${theme.cardBorder}`,
            boxShadow: theme.shadow,
            overflow: 'hidden',
          }}
        >
          {/* macOS 文档顶栏 */}
          <div
            style={{
              background: theme.surfaceAlt,
              borderBottom: `1.5px solid ${theme.cardBorder}`,
              padding: '16px 24px',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
            }}
          >
            <div style={{display: 'flex', alignItems: 'center', gap: 12}}>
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
                  fontFamily: 'ui-monospace, SFMono-Regular, Consolas, monospace',
                }}
              >
                {windowTitle}
              </span>
            </div>
            <div
              style={{
                background: theme.highlightBg,
                color: theme.textPrimary,
                border: `2px solid ${theme.highlight}`,
                borderRadius: 12,
                padding: '5px 16px',
                fontSize: 22,
                fontWeight: 800,
              }}
            >
              {tag}
            </div>
          </div>

          {/* 正文行 + 荧光笔划线高亮 */}
          <div style={{padding: '28px 30px', display: 'flex', flexDirection: 'column', gap: 20}}>
            {lines.map((line, idx) => {
              const hasHl = Boolean(highlight && line.includes(highlight));
              if (!hasHl) {
                return (
                  <div
                    key={idx}
                    style={{
                      color: theme.textPrimary,
                      fontSize: 31,
                      fontWeight: 600,
                      lineHeight: 1.5,
                    }}
                  >
                    {line}
                  </div>
                );
              }
              const pos = line.indexOf(highlight);
              const before = line.slice(0, pos);
              const after = line.slice(pos + highlight.length);
              return (
                <div
                  key={idx}
                  style={{
                    color: theme.textPrimary,
                    fontSize: 31,
                    fontWeight: 700,
                    lineHeight: 1.5,
                  }}
                >
                  <span>{before}</span>
                  <span style={{position: 'relative', display: 'inline-block', padding: '0 8px'}}>
                    <span
                      style={{
                        position: 'absolute',
                        left: 0,
                        bottom: 3,
                        height: '78%',
                        width: `${brushWidthPct}%`,
                        background: theme.highlightBg,
                        borderRadius: 8,
                        zIndex: 0,
                      }}
                    />
                    <span style={{position: 'relative', zIndex: 1, fontWeight: 900}}>{highlight}</span>
                  </span>
                  <span>{after}</span>
                </div>
              );
            })}
          </div>

          {footerNote && (
            <div
              style={{
                borderTop: `1px solid ${theme.cardBorder}`,
                padding: '14px 30px',
                color: theme.textSecondary,
                fontSize: 22,
                fontWeight: 700,
              }}
            >
              {footerNote}
            </div>
          )}
        </div>
      </div>
    </AbsoluteFill>
  );
};
