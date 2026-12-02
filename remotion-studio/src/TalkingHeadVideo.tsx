import React from 'react';
import {
  AbsoluteFill,
  Img,
  OffthreadVideo,
  Sequence,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from 'remotion';
import type {TalkingHeadProps} from './types';

const resolveMediaSrc = (src: string): string => {
  if (!src) return '';
  if (src.startsWith('http://') || src.startsWith('https://') || src.startsWith('data:')) {
    return src;
  }
  return staticFile(src.replace(/^\/+/, ''));
};

const HighlightedText: React.FC<{text: string; highlight?: string}> = ({text, highlight}) => {
  if (!highlight || !text.includes(highlight)) {
    return <span>{text}</span>;
  }
  const idx = text.indexOf(highlight);
  const before = text.slice(0, idx);
  const after = text.slice(idx + highlight.length);
  return (
    <span>
      {before}
      <span
        style={{
          color: '#FDE047',
          textShadow: '0 4px 16px rgba(0,0,0,0.9)',
          padding: '0 4px',
        }}
      >
        {highlight}
      </span>
      {after}
    </span>
  );
};

export const TalkingHeadVideo: React.FC<TalkingHeadProps> = ({
  title,
  badgeText,
  videoSrc,
  cuts,
  captions,
  brolls,
}) => {
  const frame = useCurrentFrame();
  const {fps, durationInFrames} = useVideoConfig();

  // 1. 计算当前切段对应的推拉景别 (Zoom Punch-in)
  let activeCutIndex = 0;
  for (let i = 0; i < cuts.length; i++) {
    if (frame >= cuts[i].startFrame) {
      activeCutIndex = i;
    } else {
      break;
    }
  }
  const currentCut = cuts[activeCutIndex] ?? {startFrame: 0, zoom: 1};
  const prevCut = cuts[Math.max(0, activeCutIndex - 1)] ?? currentCut;
  const punchProgress = spring({
    frame: Math.max(0, frame - currentCut.startFrame),
    fps,
    config: {damping: 18, stiffness: 180, mass: 0.7},
  });
  const cameraScale = interpolate(
    punchProgress,
    [0, 1],
    [prevCut.zoom, currentCut.zoom],
  );

  // 2. 开场 Hook 标题卡片动效（前 2.6 秒）
  const hookDuration = Math.round(fps * 2.6);
  const hookIn = spring({
    frame,
    fps,
    config: {damping: 14, stiffness: 140},
  });
  const hookOut = interpolate(
    frame,
    [hookDuration - 12, hookDuration],
    [1, 0],
    {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'},
  );
  const hookOpacity = Math.min(hookIn, hookOut);
  const hookY = interpolate(hookIn, [0, 1], [-36, 0]);

  // 3. 当前激活字幕
  const activeCaption = captions.find(
    (c) => frame >= c.startFrame && frame <= c.endFrame,
  );
  const captionSpring = activeCaption
    ? spring({
        frame: Math.max(0, frame - activeCaption.startFrame),
        fps,
        config: {damping: 15, stiffness: 220, mass: 0.6},
      })
    : 0;

  // 4. 顶部进度条
  const progressPct = Math.min(100, Math.max(0, (frame / Math.max(1, durationInFrames - 1)) * 100));

  const resolvedVideo = resolveMediaSrc(videoSrc);

  return (
    <AbsoluteFill style={{backgroundColor: '#141210', fontFamily: '"PingFang SC", "Microsoft YaHei", sans-serif'}}>
      {/* 主口播画面 + 跳剪推拉 */}
      <AbsoluteFill
        style={{
          transform: `scale(${cameraScale})`,
          transformOrigin: 'center 38%',
        }}
      >
        {resolvedVideo ? (
          <OffthreadVideo
            src={resolvedVideo}
            style={{width: '100%', height: '100%', objectFit: 'cover'}}
          />
        ) : (
          <AbsoluteFill
            style={{
              background: 'linear-gradient(180deg, #292524 0%, #1C1917 100%)',
              justifyContent: 'center',
              alignItems: 'center',
              color: '#A8A29E',
              fontSize: 36,
            }}
          >
            等待导入视频素材...
          </AbsoluteFill>
        )}
      </AbsoluteFill>

      {/* 底部轻微暗角渐变，保证字幕清晰 */}
      <AbsoluteFill
        style={{
          background:
            'linear-gradient(180deg, rgba(0,0,0,0.22) 0%, rgba(0,0,0,0) 22%, rgba(0,0,0,0) 64%, rgba(0,0,0,0.62) 100%)',
          pointerEvents: 'none',
        }}
      />

      {/* 顶部进度条 */}
      <div
        style={{
          position: 'absolute',
          top: 0,
          left: 0,
          right: 0,
          height: 8,
          backgroundColor: 'rgba(255,255,255,0.16)',
        }}
      >
        <div
          style={{
            width: `${progressPct}%`,
            height: '100%',
            background: 'linear-gradient(90deg, #F59E0B, #FDE047)',
          }}
        />
      </div>

      {/* 开场 Hook 标题卡片 */}
      {frame < hookDuration && (
        <div
          style={{
            position: 'absolute',
            top: 130,
            left: 60,
            right: 60,
            display: 'flex',
            flexDirection: 'column',
            alignItems: 'center',
            opacity: hookOpacity,
            transform: `translateY(${hookY}px)`,
          }}
        >
          <div
            style={{
              backgroundColor: '#FDE047',
              color: '#1C1917',
              fontSize: 30,
              fontWeight: 800,
              padding: '10px 26px',
              borderRadius: 999,
              boxShadow: '0 10px 28px rgba(0,0,0,0.35)',
              marginBottom: 18,
              letterSpacing: 1,
            }}
          >
            {badgeText || '💡 效率干货'}
          </div>
          <div
            style={{
              backgroundColor: 'rgba(28, 25, 23, 0.86)',
              color: '#FAF8F5',
              fontSize: 48,
              fontWeight: 800,
              lineHeight: 1.32,
              textAlign: 'center',
              padding: '22px 34px',
              borderRadius: 24,
              border: '2px solid rgba(255,255,255,0.18)',
              boxShadow: '0 18px 42px rgba(0,0,0,0.45)',
            }}
          >
            {title}
          </div>
        </div>
      )}

      {/* 手绘 B-Roll 卡片弹窗 */}
      {brolls.map((broll, idx) => (
        <Sequence
          key={`${broll.imageSrc}-${idx}`}
          from={broll.startFrame}
          durationInFrames={broll.durationFrames}
        >
          <BrollCard broll={broll} />
        </Sequence>
      ))}

      {/* 动感弹出字幕（避开底部抖音/小红书遮挡区） */}
      {activeCaption && (
        <div
          style={{
            position: 'absolute',
            bottom: 240,
            left: 56,
            right: 56,
            display: 'flex',
            justifyContent: 'center',
            transform: `scale(${interpolate(captionSpring, [0, 1], [0.9, 1])})`,
            opacity: interpolate(captionSpring, [0, 1], [0.2, 1]),
          }}
        >
          <div
            style={{
              backgroundColor: 'rgba(20, 18, 16, 0.76)',
              color: '#FFFFFF',
              fontSize: 48,
              fontWeight: 800,
              lineHeight: 1.35,
              textAlign: 'center',
              padding: '16px 30px',
              borderRadius: 20,
              border: '1.5px solid rgba(255,255,255,0.14)',
              boxShadow: '0 12px 30px rgba(0,0,0,0.45)',
              textShadow: '0 3px 10px rgba(0,0,0,0.85)',
              maxWidth: '94%',
            }}
          >
            <HighlightedText
              text={activeCaption.text}
              highlight={activeCaption.highlight}
            />
          </div>
        </div>
      )}
    </AbsoluteFill>
  );
};

const BrollCard: React.FC<{broll: TalkingHeadProps['brolls'][number]}> = ({broll}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();

  const enter = spring({
    frame,
    fps,
    config: {damping: 16, stiffness: 150},
  });
  const translateY = interpolate(enter, [0, 1], [80, 0]);
  const cardScale = interpolate(enter, [0, 1], [0.92, 1]);
  const kenBurns = interpolate(frame, [0, Math.max(1, broll.durationFrames)], [1.0, 1.05]);
  const fadeOut = interpolate(
    frame,
    [Math.max(0, broll.durationFrames - 10), broll.durationFrames],
    [1, 0],
    {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'},
  );

  return (
    <div
      style={{
        position: 'absolute',
        top: 190,
        left: 90,
        right: 90,
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        opacity: Math.min(enter, fadeOut),
        transform: `translateY(${translateY}px) scale(${cardScale})`,
      }}
    >
      <div
        style={{
          width: '100%',
          backgroundColor: '#FAF8F5',
          borderRadius: 28,
          padding: 16,
          boxShadow: '0 24px 60px rgba(0,0,0,0.55)',
          border: '2px solid rgba(255,255,255,0.75)',
        }}
      >
        <div
          style={{
            overflow: 'hidden',
            borderRadius: 18,
            aspectRatio: '16 / 10',
            backgroundColor: '#F3EFEA',
          }}
        >
          <Img
            src={resolveMediaSrc(broll.imageSrc)}
            style={{
              width: '100%',
              height: '100%',
              objectFit: 'cover',
              transform: `scale(${kenBurns})`,
            }}
          />
        </div>
        {broll.label && (
          <div
            style={{
              marginTop: 12,
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              gap: 10,
              color: '#292524',
              fontSize: 32,
              fontWeight: 700,
            }}
          >
            <span>📌</span>
            <span>{broll.label}</span>
          </div>
        )}
      </div>
    </div>
  );
};
