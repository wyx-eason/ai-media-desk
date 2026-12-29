import React from 'react';
import {
  AbsoluteFill,
  Audio,
  OffthreadVideo,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from 'remotion';

export type SceneMode = 'circle_pip_stage' | 'infographic_corner_pip' | 'spotlight_doc';
export type BgTheme = 'paper' | 'dark' | 'forest';
export type BeatPropKind =
  | 'hero_card'
  | 'calendar_flip'
  | 'stamp_card'
  | 'arrow_compare'
  | 'thought_bubble'
  | 'infographic_collage'
  | 'spotlight_doc';

export interface EditorialBeat {
  start: number;
  end: number;
  bg: BgTheme;
  scene_mode: SceneMode;
  prop: BeatPropKind;
  caption: string;
  headline?: string;
  subhead?: string;
  tag?: string;
  label?: string;
  sub?: string;
  card_title?: string;
  tier?: string;
  stamp?: string;
  old_title?: string;
  old_stamp?: string;
  new_title?: string;
  new_sub?: string;
  new_highlight?: string;
  badge?: string;
  doc_url?: string;
  doc_heading?: string;
  doc_lines?: string[];
  pills?: string[];
  step_from?: string;
  step_to?: string;
  collage_label?: string;
}

export interface EditorialStageProps {
  fps?: number;
  durationInFrames?: number;
  aRollSrc?: string;
  audioSrc?: string;
  beats: EditorialBeat[];
}

export interface EditorialVerticalWrapProps extends EditorialStageProps {
  titleLine1: string;
  titleLine2: string;
  footerTag: string;
}

const FONT_STACK = '"Microsoft YaHei", "PingFang SC", "Noto Sans SC", system-ui, sans-serif';

const resolveMedia = (src?: string): string => {
  if (!src) return '';
  if (src.startsWith('http://') || src.startsWith('https://') || src.startsWith('data:')) {
    return src;
  }
  return staticFile(src);
};

const Backdrop: React.FC<{theme: BgTheme}> = ({theme}) => {
  const bgStyle: React.CSSProperties =
    theme === 'paper'
      ? {
          background:
            'radial-gradient(ellipse at 50% 45%, #F6F1E5 0%, #EAE2CF 68%, #DDD2BA 100%)',
        }
      : theme === 'forest'
        ? {
            background:
              'radial-gradient(ellipse at 35% 35%, #163626 0%, #0C2117 62%, #07130D 100%)',
          }
        : {
            background:
              'radial-gradient(ellipse at 52% 32%, #29241D 0%, #141311 58%, #0B0A09 100%)',
          };

  return (
    <AbsoluteFill style={bgStyle}>
      {/* Subtle grain texture via inline SVG */}
      <svg
        width="100%"
        height="100%"
        style={{position: 'absolute', inset: 0, opacity: theme === 'paper' ? 0.06 : 0.04, pointerEvents: 'none'}}
      >
        <filter id="editorialGrain">
          <feTurbulence type="fractalNoise" baseFrequency="0.85" numOctaves="3" stitchTiles="stitch" />
        </filter>
        <rect width="100%" height="100%" filter="url(#editorialGrain)" />
      </svg>
    </AbsoluteFill>
  );
};

const SpeakerAvatar: React.FC<{aRollSrc?: string; size: number; rounded: string; frame: number}> = ({
  aRollSrc,
  size,
  rounded,
  frame,
}) => {
  const bob = Math.sin(frame / 12) * 2.5;
  const mouthH = 4 + Math.abs(Math.sin(frame / 3.5)) * 7;

  return (
    <div
      style={{
        width: size,
        height: size,
        borderRadius: rounded,
        overflow: 'hidden',
        border: '5px solid rgba(255,255,255,0.92)',
        boxShadow: '0 22px 48px rgba(10,10,12,0.28), 0 4px 12px rgba(10,10,12,0.14)',
        background: 'linear-gradient(180deg, #EFECE4 0%, #DDD7CA 100%)',
        position: 'relative',
      }}
    >
      {aRollSrc ? (
        <OffthreadVideo
          src={resolveMedia(aRollSrc)}
          style={{width: '100%', height: '100%', objectFit: 'cover'}}
        />
      ) : (
        <svg viewBox="0 0 200 200" width="100%" height="100%">
          <circle cx="100" cy="95" r="88" fill="#F4F1EA" />
          <ellipse cx="100" cy="186" rx="68" ry="52" fill="#323842" />
          <polygon points="80,140 100,166 120,140" fill="#F8F8F8" />
          <g transform={`translate(0, ${bob})`}>
            <ellipse cx="100" cy="88" rx="37" ry="42" fill="#E3BC9E" />
            <path d="M62,84 C62,42 138,42 138,84 C128,66 72,66 62,84 Z" fill="#231F1E" />
            <circle cx="85" cy="84" r="4" fill="#22201E" />
            <circle cx="115" cy="84" r="4" fill="#22201E" />
            <rect x="91" y="102" width="18" height={mouthH} rx="4" fill="#9E564C" />
          </g>
        </svg>
      )}
    </div>
  );
};

const BeatStage: React.FC<{beat: EditorialBeat; localFrame: number; fps: number}> = ({
  beat,
  localFrame,
  fps,
}) => {
  const enter = spring({
    frame: localFrame,
    fps,
    config: {damping: 13, stiffness: 200, mass: 0.9},
  });
  const delayed = spring({
    frame: Math.max(0, localFrame - 8),
    fps,
    config: {damping: 12, stiffness: 220, mass: 0.85},
  });

  if (beat.prop === 'hero_card') {
    return (
      <div style={{position: 'absolute', left: 560, top: 270, width: 1240, height: 500, display: 'flex', alignItems: 'center', gap: 68}}>
        <div style={{opacity: Math.min(1, enter), transform: `translateX(${(1 - enter) * -36}px)`}}>
          <div style={{fontSize: 108, fontWeight: 800, color: '#D8B472', letterSpacing: -2, lineHeight: 1.05}}>
            {beat.headline || 'H100'}
          </div>
          <div style={{fontSize: 34, fontWeight: 600, color: 'rgba(225,220,208,0.88)', marginTop: 14}}>
            {beat.subhead || 'NVIDIA · 算力与模型生态'}
          </div>
        </div>
        <div style={{position: 'relative', transform: `scale(${0.88 + 0.12 * enter}) rotate(-2.5deg)`}}>
          <div
            style={{
              width: 520,
              height: 320,
              borderRadius: 26,
              background: 'linear-gradient(145deg, #2A251E 0%, #191714 100%)',
              border: '2px solid rgba(214,178,112,0.55)',
              boxShadow: '0 28px 64px rgba(0,0,0,0.55)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
            }}
          >
            <div
              style={{
                width: 170,
                height: 150,
                borderRadius: 18,
                background: '#16181C',
                border: '3px solid #7CA884',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                fontSize: 46,
                fontWeight: 800,
                color: '#E9CE91',
                boxShadow: 'inset 0 0 24px rgba(216,180,114,0.2)',
              }}
            >
              AI
            </div>
          </div>
          <div
            style={{
              position: 'absolute',
              right: -28,
              top: -28,
              padding: '14px 28px',
              borderRadius: 10,
              background: '#EED698',
              border: '2px solid #C4A562',
              color: '#3A2412',
              fontSize: 40,
              fontWeight: 800,
              transform: `scale(${delayed}) rotate(5deg)`,
              boxShadow: '0 14px 28px rgba(0,0,0,0.35)',
            }}
          >
            {beat.tag || '¥200,000+'}
          </div>
        </div>
      </div>
    );
  }

  if (beat.prop === 'calendar_flip') {
    return (
      <div
        style={{
          position: 'absolute',
          left: 980,
          top: 325,
          width: 320,
          height: 340,
          borderRadius: 34,
          background: '#FFFFFF',
          border: '2px solid #E4DFD4',
          boxShadow: '0 26px 56px rgba(35,30,20,0.16)',
          overflow: 'hidden',
          transform: `scale(${enter})`,
        }}
      >
        <div style={{height: 96, background: '#C63830', display: 'flex', justifyContent: 'space-around', alignItems: 'center'}}>
          <div style={{width: 24, height: 24, borderRadius: 12, background: '#4B4844'}} />
          <div style={{width: 24, height: 24, borderRadius: 12, background: '#4B4844'}} />
        </div>
        <div style={{textAlign: 'center', marginTop: 46, fontSize: 64, fontWeight: 800, color: '#262422'}}>
          {beat.label || '前几天'}
        </div>
        <div style={{textAlign: 'center', marginTop: 14, fontSize: 26, color: '#87827A'}}>
          {beat.sub || '换了订阅套餐'}
        </div>
      </div>
    );
  }

  if (beat.prop === 'stamp_card') {
    const slamScale = interpolate(delayed, [0, 1], [1.55, 1.0]);
    return (
      <div
        style={{
          position: 'absolute',
          left: 960,
          top: 280,
          width: 380,
          height: 440,
          borderRadius: 34,
          background: 'linear-gradient(160deg, #222328 0%, #15161A 100%)',
          border: '2px solid #44474F',
          boxShadow: '0 30px 64px rgba(15,15,18,0.28)',
          transform: `scale(${enter}) rotate(6deg)`,
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'center',
          gap: 24,
        }}
      >
        <div style={{fontSize: 44, fontWeight: 800, color: '#F0F1F4'}}>{beat.card_title || 'GPT Pro'}</div>
        <div
          style={{
            padding: '14px 36px',
            borderRadius: 14,
            background: '#FCF5F4',
            border: '5px solid #CC302A',
            color: '#CC302A',
            fontSize: 52,
            fontWeight: 900,
            opacity: Math.min(1, delayed * 2),
            transform: `scale(${slamScale})`,
            boxShadow: '0 10px 24px rgba(0,0,0,0.22)',
          }}
        >
          {beat.stamp || '× 已退订'}
        </div>
        <div
          style={{
            padding: '8px 32px',
            borderRadius: 16,
            background: '#2E3036',
            border: '1px solid #5F626A',
            color: '#E8E8EC',
            fontSize: 34,
            fontWeight: 700,
          }}
        >
          {beat.tier || '20X'}
        </div>
      </div>
    );
  }

  if (beat.prop === 'arrow_compare') {
    return (
      <div style={{position: 'absolute', left: 660, top: 320, width: 1120, height: 380, display: 'flex', alignItems: 'center', gap: 44}}>
        <div
          style={{
            width: 300,
            height: 340,
            borderRadius: 28,
            background: '#1B1C20',
            border: '2px solid #42454D',
            boxShadow: '0 22px 48px rgba(15,15,18,0.22)',
            transform: `translateX(${(1 - enter) * 180}px) rotate(4deg)`,
            display: 'flex',
            flexDirection: 'column',
            alignItems: 'center',
            justifyContent: 'center',
            gap: 22,
          }}
        >
          <div style={{fontSize: 38, fontWeight: 800, color: '#E2E2E6'}}>{beat.old_title || 'GPT Pro'}</div>
          <div style={{padding: '10px 24px', borderRadius: 10, background: '#FCF5F4', border: '4px solid #CC302A', color: '#CC302A', fontSize: 38, fontWeight: 900}}>
            {beat.old_stamp || '× 已退订'}
          </div>
        </div>
        <div style={{fontSize: 64, fontWeight: 700, color: '#44403A', opacity: delayed}}>→</div>
        <div
          style={{
            position: 'relative',
            width: 520,
            height: 360,
            borderRadius: 24,
            background: '#FFFFFF',
            border: '2px solid #D8D6D0',
            boxShadow: '0 26px 56px rgba(25,24,20,0.16)',
            transform: `scale(${delayed}) rotate(-1.5deg)`,
            padding: 32,
          }}
        >
          <div style={{display: 'flex', gap: 10, marginBottom: 20}}>
            <div style={{width: 14, height: 14, borderRadius: 7, background: '#EB5F57'}} />
            <div style={{width: 14, height: 14, borderRadius: 7, background: '#F4BD4F'}} />
            <div style={{width: 14, height: 14, borderRadius: 7, background: '#62C554'}} />
          </div>
          <div style={{fontSize: 44, fontWeight: 800, color: '#202228'}}>{beat.new_title || 'Gemini Ultra'}</div>
          <div style={{fontSize: 24, color: '#686C76', marginTop: 10}}>{beat.new_sub || '20X 额度 · Flow / Veo / Agent 全打通'}</div>
          <div style={{marginTop: 28, padding: '20px 24px', borderRadius: 16, background: '#F4F8FF', border: '2px solid #4285F4'}}>
            <div style={{fontSize: 32, fontWeight: 800, color: '#2462D4'}}>{beat.new_highlight || '升级方案已激活'}</div>
            <div style={{fontSize: 20, color: '#6E80A5', marginTop: 6}}>Full Ecosystem Access</div>
          </div>
          <div
            style={{
              position: 'absolute',
              right: -20,
              top: -18,
              padding: '10px 22px',
              borderRadius: 12,
              background: '#D0342E',
              color: '#FFFFFF',
              fontSize: 26,
              fontWeight: 800,
              transform: 'rotate(5deg)',
            }}
          >
            {beat.badge || 'Ultra 20X'}
          </div>
        </div>
      </div>
    );
  }

  if (beat.prop === 'thought_bubble') {
    const rot = localFrame * 2.2;
    return (
      <div style={{position: 'absolute', left: 580, top: 345, display: 'flex', alignItems: 'center', gap: 36}}>
        <div style={{width: 20, height: 20, borderRadius: 10, background: '#FFF', border: '2px solid #C3BCAC', transform: `scale(${enter})`}} />
        <div style={{width: 34, height: 34, borderRadius: 17, background: '#FFF', border: '2px solid #C3BCAC', transform: `scale(${delayed})`}} />
        <div
          style={{
            width: 540,
            height: 300,
            borderRadius: 110,
            background: '#FFFDF6',
            border: '3px solid #DED4BA',
            boxShadow: '0 24px 56px rgba(35,30,20,0.14)',
            transform: `scale(${delayed})`,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
          }}
        >
          <svg width="180" height="180" viewBox="0 0 180 180">
            <g transform={`rotate(${rot} 90 90)`}>
              <circle cx="90" cy="90" r="68" fill="none" stroke="#D0AE68" strokeWidth="5" strokeDasharray="115 95" strokeLinecap="round" />
            </g>
            <path d="M90 42 L103 77 L138 90 L103 103 L90 138 L77 103 L42 90 L77 77 Z" fill="#4285F4" />
          </svg>
        </div>
      </div>
    );
  }

  if (beat.prop === 'infographic_collage') {
    const pills = beat.pills || ['故事', '低门槛'];
    return (
      <div style={{position: 'absolute', left: 120, top: 150, width: 1280, height: 740}}>
        <div style={{display: 'flex', gap: 16, marginBottom: 42, opacity: enter}}>
          {pills.map((p) => (
            <div
              key={p}
              style={{
                padding: '10px 26px',
                borderRadius: 999,
                background: 'rgba(72, 206, 132, 0.16)',
                border: '1.5px solid rgba(72, 206, 132, 0.55)',
                color: '#76F0A8',
                fontSize: 30,
                fontWeight: 700,
              }}
            >
              {p}
            </div>
          ))}
        </div>
        <div style={{transform: `translateY(${(1 - enter) * 32}px)`, opacity: enter}}>
          <div style={{fontSize: 82, fontWeight: 900, color: '#F4F7F5', letterSpacing: -1}}>
            {beat.step_from || 'Seedance 2.0'}
          </div>
          <div style={{fontSize: 64, fontWeight: 800, color: '#76F0A8', marginTop: 14, opacity: delayed}}>
            → {beat.step_to || 'Seedance 2.5'}
          </div>
        </div>
        {/* Layered depth collage cards */}
        <div style={{display: 'flex', gap: 24, marginTop: 56}}>
          {[0, 1, 2].map((i) => {
            const cSpring = spring({frame: Math.max(0, localFrame - i * 5), fps, config: {damping: 14, stiffness: 190}});
            return (
              <div
                key={i}
                style={{
                  width: 340,
                  height: 220,
                  borderRadius: 20,
                  background: 'linear-gradient(145deg, rgba(255,255,255,0.12) 0%, rgba(255,255,255,0.04) 100%)',
                  border: '1.5px solid rgba(118,240,168,0.32)',
                  backdropFilter: 'blur(8px)',
                  transform: `scale(${cSpring}) rotate(${(i - 1) * 2.5}deg)`,
                  padding: 24,
                  color: '#E8F3EC',
                  boxShadow: '0 20px 42px rgba(0,0,0,0.35)',
                }}
              >
                <div style={{fontSize: 22, color: '#76F0A8', fontWeight: 700}}>LAYER 0{i + 1}</div>
                <div style={{fontSize: 32, fontWeight: 800, marginTop: 14}}>
                  {i === 0 ? '视觉隐喻' : i === 1 ? '景深拼贴' : beat.collage_label || '高密度信息图'}
                </div>
              </div>
            );
          })}
        </div>
      </div>
    );
  }

  // spotlight_doc
  const hl1 = interpolate(localFrame, [10, 26], [0, 100], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  const hl2 = interpolate(localFrame, [22, 38], [0, 100], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  const lines = beat.doc_lines || [
    '• 25,000 月度 AI Credits（Flow + Veo 3.1）',
    '• 最高额度 Gemini 4 Neon / Deep Think 深度推理',
    '• 完整 Agent 工具链与本地工作流直连能力',
    '• 30TB 云存储 + YouTube Premium 全家桶',
  ];

  return (
    <div style={{position: 'absolute', inset: 0, display: 'flex', alignItems: 'center', justifyContent: 'center', perspective: 1200}}>
      <div
        style={{
          width: 880,
          height: 640,
          borderRadius: 24,
          background: '#FCFCFA',
          border: '2px solid #D2D2CE',
          boxShadow: '0 36px 88px rgba(0,0,0,0.62)',
          transform: `scale(${0.92 + 0.08 * enter}) rotateX(3deg) rotateZ(-1.2deg)`,
          overflow: 'hidden',
        }}
      >
        <div style={{height: 54, background: '#F0F0EE', display: 'flex', alignItems: 'center', padding: '0 24px', gap: 10}}>
          <div style={{width: 14, height: 14, borderRadius: 7, background: '#EB5F57'}} />
          <div style={{width: 14, height: 14, borderRadius: 7, background: '#F4BD4F'}} />
          <div style={{width: 14, height: 14, borderRadius: 7, background: '#62C554'}} />
          <div style={{marginLeft: 210, fontSize: 22, color: '#787A80'}}>{beat.doc_url || 'one.google.com/ai-ultra'}</div>
        </div>
        <div style={{padding: '44px 68px'}}>
          <div style={{fontSize: 40, fontWeight: 800, color: '#1C1E24', marginBottom: 38}}>
            {beat.doc_heading || 'Google AI Ultra · 隐藏权益清单'}
          </div>
          {lines.map((line, idx) => {
            const hlW = idx === 0 ? hl1 : idx === 2 ? hl2 : 0;
            return (
              <div key={idx} style={{position: 'relative', fontSize: 30, fontWeight: idx === 0 || idx === 2 ? 700 : 400, color: '#24262C', marginBottom: 34, padding: '6px 10px'}}>
                {hlW > 0 && (
                  <div
                    style={{
                      position: 'absolute',
                      left: 0,
                      top: 2,
                      bottom: 2,
                      width: `${hlW}%`,
                      background: 'rgba(255, 224, 92, 0.72)',
                      borderRadius: 8,
                      zIndex: 0,
                    }}
                  />
                )}
                <span style={{position: 'relative', zIndex: 1}}>{line}</span>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
};

export const EditorialStage16x9: React.FC<EditorialStageProps> = ({aRollSrc, audioSrc, beats}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = frame / fps;
  const curBeat = beats.find((b) => t >= b.start && t < b.end) || beats[beats.length - 1];
  const localFrame = Math.max(0, frame - Math.round(curBeat.start * fps));
  const isDark = curBeat.bg !== 'paper';

  const pipEnter = spring({frame, fps, config: {damping: 14, stiffness: 190}});

  return (
    <AbsoluteFill style={{fontFamily: FONT_STACK}}>
      {audioSrc ? <Audio src={resolveMedia(audioSrc)} /> : null}
      <Backdrop theme={curBeat.bg} />

      <BeatStage beat={curBeat} localFrame={localFrame} fps={fps} />

      {/* Left Circular PiP (硅基老友风) */}
      {curBeat.scene_mode === 'circle_pip_stage' && (
        <div
          style={{
            position: 'absolute',
            left: 140,
            top: 345,
            transform: `scale(${pipEnter})`,
          }}
        >
          <SpeakerAvatar aRollSrc={aRollSrc} size={340} rounded="50%" frame={frame} />
        </div>
      )}

      {/* Top-Right Rounded Corner PiP (十字路口风) */}
      {curBeat.scene_mode === 'infographic_corner_pip' && (
        <div
          style={{
            position: 'absolute',
            right: 72,
            top: 64,
            transform: `scale(${pipEnter})`,
          }}
        >
          <SpeakerAvatar aRollSrc={aRollSrc} size={230} rounded="28px" frame={frame} />
        </div>
      )}

      {/* Restrained Editorial Pill Caption */}
      {curBeat.caption && (
        <div
          style={{
            position: 'absolute',
            left: 0,
            right: 0,
            bottom: 42,
            display: 'flex',
            justifyContent: 'center',
          }}
        >
          <div
            style={{
              padding: '10px 28px',
              borderRadius: 14,
              background: isDark ? 'rgba(20,20,24,0.82)' : 'rgba(255,255,255,0.88)',
              border: isDark ? '1px solid rgba(110,108,100,0.45)' : '1px solid rgba(214,206,190,0.85)',
              color: isDark ? '#F2F0EA' : '#2A2824',
              fontSize: 32,
              fontWeight: 700,
              boxShadow: '0 8px 20px rgba(0,0,0,0.12)',
            }}
          >
            {curBeat.caption}
          </div>
        </div>
      )}
    </AbsoluteFill>
  );
};

export const EditorialVerticalWrap9x16: React.FC<EditorialVerticalWrapProps> = (props) => {
  return (
    <AbsoluteFill style={{background: '#070709', fontFamily: FONT_STACK}}>
      <div style={{position: 'absolute', top: 320, left: 0, right: 0, textAlign: 'center'}}>
        <div style={{fontSize: 64, fontWeight: 800, color: '#F5F3EE', lineHeight: 1.28}}>{props.titleLine1}</div>
        <div style={{fontSize: 64, fontWeight: 800, color: '#E8C47A', lineHeight: 1.28}}>{props.titleLine2}</div>
      </div>

      {/* Embedded 16:9 Stage (1080x608) */}
      <div
        style={{
          position: 'absolute',
          top: 656,
          left: 0,
          width: 1080,
          height: 608,
          overflow: 'hidden',
          borderTop: '2px solid #303036',
          borderBottom: '2px solid #303036',
        }}
      >
        <div style={{width: 1920, height: 1080, transform: 'scale(0.5625)', transformOrigin: 'top left'}}>
          <EditorialStage16x9 {...props} />
        </div>
      </div>

      <div style={{position: 'absolute', top: 1340, left: 0, right: 0, textAlign: 'center', fontSize: 28, color: '#918E88'}}>
        {props.footerTag}
      </div>
    </AbsoluteFill>
  );
};
