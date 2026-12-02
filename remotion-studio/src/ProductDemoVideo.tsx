import React from 'react';
import {
  AbsoluteFill,
  Audio,
  Img,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from 'remotion';
import type {DemoCaptionItem, DemoSceneRange, ProductDemoProps} from './demoTypes';

const FONT_STACK =
  '"PingFang SC", "Microsoft YaHei", "Noto Sans SC", -apple-system, BlinkMacSystemFont, sans-serif';

const SceneHeader: React.FC<{tag: string; title: string; localFrame: number; fps: number}> = ({
  tag,
  title,
  localFrame,
  fps,
}) => {
  const enter = spring({frame: localFrame, fps, config: {damping: 16, stiffness: 180}});
  return (
    <div
      style={{
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        marginBottom: 34,
        opacity: enter,
        transform: `translateY(${interpolate(enter, [0, 1], [22, 0])}px)`,
      }}
    >
      <div
        style={{
          background: 'rgba(250, 204, 21, 0.16)',
          border: '1px solid rgba(250, 204, 21, 0.45)',
          color: '#FDE047',
          fontSize: 28,
          fontWeight: 700,
          padding: '8px 24px',
          borderRadius: 999,
          marginBottom: 16,
          letterSpacing: 1,
        }}
      >
        {tag}
      </div>
      <div
        style={{
          color: '#F8FAFC',
          fontSize: 54,
          fontWeight: 900,
          textAlign: 'center',
          lineHeight: 1.2,
          letterSpacing: -0.5,
        }}
      >
        {title}
      </div>
    </div>
  );
};

/* ---------- Scene 1: 剪映多轨道自己长出来（动画 + 真实剪映截图实拍） ---------- */
const HookTimelineScene: React.FC<{
  localFrame: number;
  fps: number;
  title: string;
  badgeText: string;
  jianyingImg: string;
}> = ({localFrame, fps, title, badgeText, jianyingImg}) => {
  const tracks = [
    {
      label: '字幕轨',
      color: '#FACC15',
      textColor: '#111827',
      blocks: [
        {left: 2, width: 16, text: '剪映轨道', delay: 18},
        {left: 20, width: 19, text: '自己长出来', delay: 24},
        {left: 41, width: 17, text: '自动切气口', delay: 30},
        {left: 60, width: 18, text: '重点高亮', delay: 36},
        {left: 80, width: 18, text: '10秒导出', delay: 42},
      ],
    },
    {
      label: '标题卡',
      color: '#38BDF8',
      textColor: '#0F172A',
      blocks: [
        {left: 2, width: 28, text: 'Hook 开场大字', delay: 12},
        {left: 52, width: 22, text: 'B-roll 标签', delay: 32},
      ],
    },
    {
      label: '画中画',
      color: '#34D399',
      textColor: '#064E3B',
      blocks: [
        {left: 22, width: 20, text: '手绘流程图', delay: 14},
        {left: 50, width: 20, text: '2h vs 3min', delay: 22},
        {left: 75, width: 19, text: '线稿分镜', delay: 28},
      ],
    },
    {
      label: '主视频',
      color: '#818CF8',
      textColor: '#F8FAFC',
      blocks: [
        {left: 2, width: 24, text: 'jumpcut 1.0x', delay: 4},
        {left: 27, width: 22, text: '推近 1.09x', delay: 8},
        {left: 50, width: 23, text: '标准 1.0x', delay: 12},
        {left: 74, width: 24, text: '推近 1.09x', delay: 16},
      ],
    },
  ];

  const playheadPct = interpolate(localFrame, [0, 120], [2, 96], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });

  const cardEnter = spring({frame: localFrame, fps, config: {damping: 15, stiffness: 150}});
  const realShotPop = spring({
    frame: Math.max(0, localFrame - 75),
    fps,
    config: {damping: 14, stiffness: 150},
  });
  const realZoom = interpolate(localFrame, [75, 220], [1.02, 1.14], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });

  return (
    <div style={{width: '100%', padding: '0 44px'}}>
      <SceneHeader tag={badgeText} title={title} localFrame={localFrame} fps={fps} />

      {/* Top: Real Jianying Pro Screenshot Reveal */}
      {jianyingImg ? (
        <div
          style={{
            background: '#161B26',
            border: '2px solid rgba(56, 189, 248, 0.5)',
            borderRadius: 24,
            padding: 12,
            marginBottom: 22,
            boxShadow: '0 22px 60px rgba(0,0,0,0.55)',
            opacity: realShotPop,
            transform: `translateY(${interpolate(realShotPop, [0, 1], [24, 0])}px) scale(${interpolate(
              realShotPop,
              [0, 1],
              [0.94, 1]
            )})`,
            overflow: 'hidden',
            position: 'relative',
          }}
        >
          <div style={{overflow: 'hidden', borderRadius: 16, height: 420, position: 'relative'}}>
            <Img
              src={staticFile(jianyingImg)}
              style={{
                width: '100%',
                height: '100%',
                objectFit: 'cover',
                objectPosition: 'center bottom',
                transform: `scale(${realZoom})`,
              }}
            />
            <div
              style={{
                position: 'absolute',
                top: 14,
                left: 14,
                background: 'rgba(15, 23, 42, 0.88)',
                border: '1px solid rgba(74, 222, 128, 0.65)',
                color: '#4ADE80',
                fontSize: 22,
                fontWeight: 800,
                padding: '6px 16px',
                borderRadius: 99,
              }}
            >
              ● 真实剪映专业版实拍界面
            </div>
          </div>
        </div>
      ) : null}

      <div
        style={{
          background: '#161B26',
          border: '1px solid rgba(148, 163, 184, 0.22)',
          borderRadius: 28,
          padding: '22px 24px 26px',
          boxShadow: '0 24px 60px rgba(0,0,0,0.5)',
          transform: `scale(${interpolate(cardEnter, [0, 1], [0.94, 1])})`,
          opacity: cardEnter,
          position: 'relative',
          overflow: 'hidden',
        }}
      >
        {/* Editor top bar */}
        <div
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            marginBottom: 18,
            paddingBottom: 12,
            borderBottom: '1px solid rgba(148, 163, 184, 0.14)',
          }}
        >
          <div style={{display: 'flex', alignItems: 'center', gap: 10}}>
            <div style={{width: 12, height: 12, borderRadius: 99, background: '#EF4444'}} />
            <div style={{width: 12, height: 12, borderRadius: 99, background: '#F59E0B'}} />
            <div style={{width: 12, height: 12, borderRadius: 99, background: '#22C55E'}} />
            <span style={{color: '#E2E8F0', fontSize: 24, fontWeight: 700, marginLeft: 8}}>
              自动排轨示意 · 4 轨同步生成
            </span>
          </div>
          <div
            style={{
              background: 'rgba(34, 197, 94, 0.18)',
              color: '#4ADE80',
              fontSize: 20,
              fontWeight: 700,
              padding: '5px 14px',
              borderRadius: 99,
            }}
          >
            已同步
          </div>
        </div>

        {/* Tracks */}
        <div style={{position: 'relative', display: 'flex', flexDirection: 'column', gap: 14}}>
          {tracks.map((track) => (
            <div key={track.label} style={{display: 'flex', alignItems: 'center', gap: 12}}>
              <div
                style={{
                  width: 92,
                  color: '#94A3B8',
                  fontSize: 22,
                  fontWeight: 700,
                  textAlign: 'right',
                  flexShrink: 0,
                }}
              >
                {track.label}
              </div>
              <div
                style={{
                  flex: 1,
                  height: 62,
                  background: '#0D1119',
                  borderRadius: 12,
                  position: 'relative',
                  border: '1px solid rgba(148,163,184,0.1)',
                }}
              >
                {track.blocks.map((blk, i) => {
                  const pop = spring({
                    frame: Math.max(0, localFrame - blk.delay),
                    fps,
                    config: {damping: 12, stiffness: 220},
                  });
                  return (
                    <div
                      key={i}
                      style={{
                        position: 'absolute',
                        left: `${blk.left}%`,
                        width: `${blk.width}%`,
                        top: 6,
                        bottom: 6,
                        background: track.color,
                        color: track.textColor,
                        borderRadius: 8,
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'center',
                        fontSize: 19,
                        fontWeight: 800,
                        opacity: pop,
                        transform: `scale(${interpolate(pop, [0, 1], [0.5, 1])})`,
                        overflow: 'hidden',
                        whiteSpace: 'nowrap',
                        padding: '0 6px',
                      }}
                    >
                      {blk.text}
                    </div>
                  );
                })}
              </div>
            </div>
          ))}

          {/* Playhead */}
          <div
            style={{
              position: 'absolute',
              top: -10,
              bottom: -10,
              left: `calc(104px + (100% - 104px) * ${playheadPct / 100})`,
              width: 4,
              background: '#FFFFFF',
              boxShadow: '0 0 18px rgba(255,255,255,0.85)',
              borderRadius: 4,
            }}
          />
        </div>
      </div>
    </div>
  );
};

/* ---------- Scene 2: 一句话出全套物料 ---------- */
const IdeationAssetsScene: React.FC<{
  localFrame: number;
  fps: number;
  assets: ProductDemoProps['assets'];
}> = ({localFrame, fps, assets}) => {
  const promptText = '把 IDEA-002 一键做成完整成稿';
  const typedLen = Math.min(promptText.length, Math.floor(localFrame * 0.9));
  const showBroll = localFrame > 130;
  const brollPop = spring({
    frame: Math.max(0, localFrame - 130),
    fps,
    config: {damping: 14, stiffness: 160},
  });

  const files = [
    {name: 'script.md', desc: '5 组标题 + 65s 口播稿', delay: 24},
    {name: 'storyboard.md', desc: '6 镜时间轴 + 录屏清单', delay: 36},
    {name: 'assets/cover.jpg', desc: '自然光桌面封面', delay: 48},
    {name: 'assets/broll-*.jpg', desc: '手绘笔记配图 + 线稿分镜', delay: 60},
  ];

  return (
    <div style={{width: '100%', padding: '0 44px'}}>
      <SceneHeader tag="STEP 01 · 灵感秒变全套物料" title="敲一句话，文件自动落盘" localFrame={localFrame} fps={fps} />

      {/* Chat input pill */}
      <div
        style={{
          background: '#1E293B',
          border: '1px solid rgba(56, 189, 248, 0.4)',
          borderRadius: 22,
          padding: '22px 28px',
          marginBottom: 24,
          display: 'flex',
          alignItems: 'center',
          gap: 16,
        }}
      >
        <div
          style={{
            background: '#38BDF8',
            color: '#0F172A',
            fontWeight: 900,
            fontSize: 24,
            padding: '6px 14px',
            borderRadius: 12,
          }}
        >
          我
        </div>
        <div style={{color: '#F8FAFC', fontSize: 32, fontWeight: 700}}>
          {promptText.slice(0, typedLen)}
          <span style={{color: '#38BDF8'}}>|</span>
        </div>
      </div>

      {!showBroll ? (
        <div style={{display: 'flex', flexDirection: 'column', gap: 18}}>
          {/* File list */}
          <div
            style={{
              background: '#161B26',
              borderRadius: 24,
              padding: 22,
              border: '1px solid rgba(148,163,184,0.16)',
              display: 'grid',
              gridTemplateColumns: '1fr 1fr',
              gap: 14,
            }}
          >
            {files.map((f) => {
              const p = spring({
                frame: Math.max(0, localFrame - f.delay),
                fps,
                config: {damping: 15, stiffness: 180},
              });
              return (
                <div
                  key={f.name}
                  style={{
                    background: '#0F172A',
                    borderRadius: 16,
                    padding: '16px 18px',
                    border: '1px solid rgba(34,197,94,0.28)',
                    opacity: p,
                    transform: `translateY(${interpolate(p, [0, 1], [18, 0])}px)`,
                  }}
                >
                  <div style={{color: '#4ADE80', fontSize: 24, fontWeight: 800}}>✓ {f.name}</div>
                  <div style={{color: '#94A3B8', fontSize: 21, marginTop: 6}}>{f.desc}</div>
                </div>
              );
            })}
          </div>

          {/* Real generated cover + storyboard preview */}
          <div style={{display: 'flex', gap: 20, justifyContent: 'center'}}>
            {[
              {src: assets.cover, label: '真实封面 cover.jpg', delay: 68},
              {src: assets.storyboard, label: '6 格线稿分镜图', delay: 80},
            ].map((item) => {
              const p = spring({
                frame: Math.max(0, localFrame - item.delay),
                fps,
                config: {damping: 14, stiffness: 160},
              });
              return (
                <div
                  key={item.label}
                  style={{
                    flex: 1,
                    background: '#161B26',
                    borderRadius: 22,
                    padding: 12,
                    border: '1px solid rgba(148,163,184,0.2)',
                    opacity: p,
                    transform: `scale(${interpolate(p, [0, 1], [0.86, 1])})`,
                  }}
                >
                  <Img
                    src={staticFile(item.src)}
                    style={{
                      width: '100%',
                      height: 410,
                      objectFit: 'cover',
                      borderRadius: 14,
                    }}
                  />
                  <div style={{color: '#E2E8F0', fontSize: 23, fontWeight: 700, textAlign: 'center', marginTop: 10}}>
                    {item.label}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      ) : (
        /* Full-width hand-drawn workflow B-roll */
        <div
          style={{
            background: '#FFFDF7',
            borderRadius: 28,
            padding: 18,
            boxShadow: '0 26px 70px rgba(0,0,0,0.55)',
            transform: `scale(${interpolate(brollPop, [0, 1], [0.88, 1])})`,
            opacity: brollPop,
          }}
        >
          <Img
            src={staticFile(assets.workflow)}
            style={{width: '100%', height: 640, objectFit: 'contain', borderRadius: 18}}
          />
          <div style={{color: '#0F172A', fontSize: 30, fontWeight: 900, textAlign: 'center', marginTop: 12}}>
            手绘 B-roll：1 句灵感 → AI 导演 → 多轨道工程
          </div>
        </div>
      )}
    </div>
  );
};

/* ---------- Scene 3: AI 当导演自动切气口 + 审片纠错 ---------- */
const DirectorProofreadScene: React.FC<{localFrame: number; fps: number}> = ({localFrame, fps}) => {
  const diffs = [
    {wrong: '成搞率直接翻备', right: '成稿率直接翻倍', delay: 32},
    {wrong: '用三句话告诉我和心结论', right: '用三句话告诉我核心结论', delay: 64},
    {wrong: '改成朋友聊天的口纹', right: '改成朋友聊天的口吻', delay: 96},
  ];

  const chips = [
    {text: '音画同步切气口 ✓', color: '#38BDF8', delay: 115},
    {text: '重点词金黄高亮 ✓', color: '#FACC15', delay: 130},
    {text: '景别推拉 1.0↔1.09 ✓', color: '#34D399', delay: 145},
    {text: 'B-roll 精准卡点 ✓', color: '#C084FC', delay: 160},
  ];

  const bars = Array.from({length: 28}, (_, i) => {
    const isSilence = (i >= 7 && i <= 10) || (i >= 18 && i <= 20);
    const baseH = isSilence ? 14 : 36 + ((i * 37) % 64);
    const cutProgress = interpolate(localFrame, [15, 48], [0, 1], {
      extrapolateLeft: 'clamp',
      extrapolateRight: 'clamp',
    });
    return {isSilence, baseH, cutProgress};
  });

  return (
    <div style={{width: '100%', padding: '0 44px'}}>
      <SceneHeader tag="STEP 02 · AI 当视频导演" title="自动切气口 · 对照原稿纠错" localFrame={localFrame} fps={fps} />

      {/* Audio jumpcut waveform card */}
      <div
        style={{
          background: '#161B26',
          borderRadius: 24,
          padding: '22px 26px',
          border: '1px solid rgba(148,163,184,0.2)',
          marginBottom: 24,
        }}
      >
        <div style={{display: 'flex', justifyContent: 'space-between', marginBottom: 14}}>
          <span style={{color: '#E2E8F0', fontSize: 26, fontWeight: 800}}>✂️ Whisper + FFmpeg 音画同步跳剪</span>
          <span style={{color: '#4ADE80', fontSize: 24, fontWeight: 800}}>静音气口已自动切除</span>
        </div>
        <div style={{display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 10, height: 108}}>
          {bars.map((b, idx) => (
            <div
              key={idx}
              style={{
                width: b.isSilence ? interpolate(b.cutProgress, [0, 1], [18, 2]) : 18,
                height: b.baseH,
                borderRadius: 99,
                background: b.isSilence ? '#EF4444' : '#38BDF8',
                opacity: b.isSilence ? interpolate(b.cutProgress, [0, 1], [0.85, 0.15]) : 0.95,
              }}
            />
          ))}
        </div>
      </div>

      {/* Proofread diff card */}
      <div
        style={{
          background: '#161B26',
          borderRadius: 24,
          padding: '24px 26px',
          border: '1px solid rgba(148,163,184,0.2)',
          display: 'flex',
          flexDirection: 'column',
          gap: 18,
          marginBottom: 26,
        }}
      >
        <div style={{color: '#94A3B8', fontSize: 24, fontWeight: 700}}>
          🎬 AI 导演对照 script.md 自动审校字幕：
        </div>
        {diffs.map((d) => {
          const p = spring({
            frame: Math.max(0, localFrame - d.delay),
            fps,
            config: {damping: 14, stiffness: 170},
          });
          return (
            <div
              key={d.wrong}
              style={{
                background: '#0D1119',
                borderRadius: 16,
                padding: '16px 20px',
                display: 'flex',
                flexDirection: 'column',
                gap: 8,
                opacity: p,
                transform: `translateX(${interpolate(p, [0, 1], [-24, 0])}px)`,
              }}
            >
              <div style={{color: '#F87171', fontSize: 26, textDecoration: 'line-through', opacity: 0.85}}>
                ✕ {d.wrong}
              </div>
              <div style={{color: '#4ADE80', fontSize: 30, fontWeight: 800}}>✓ {d.right}</div>
            </div>
          );
        })}
      </div>

      {/* Feature chips */}
      <div style={{display: 'flex', flexWrap: 'wrap', gap: 14, justifyContent: 'center'}}>
        {chips.map((c) => {
          const p = spring({
            frame: Math.max(0, localFrame - c.delay),
            fps,
            config: {damping: 12, stiffness: 200},
          });
          return (
            <div
              key={c.text}
              style={{
                background: 'rgba(15, 23, 42, 0.9)',
                border: `2px solid ${c.color}`,
                color: c.color,
                fontSize: 26,
                fontWeight: 800,
                padding: '12px 22px',
                borderRadius: 999,
                opacity: p,
                transform: `scale(${interpolate(p, [0, 1], [0.7, 1])})`,
              }}
            >
              {c.text}
            </div>
          );
        })}
      </div>
    </div>
  );
};

/* ---------- Scene 4: 出口 1 Remotion + 2h vs 3min 对比 ---------- */
const RemotionExportScene: React.FC<{
  localFrame: number;
  fps: number;
  comparisonImg: string;
}> = ({localFrame, fps, comparisonImg}) => {
  const pop = spring({frame: localFrame, fps, config: {damping: 14, stiffness: 150}});
  return (
    <div style={{width: '100%', padding: '0 44px'}}>
      <SceneHeader tag="双出口 · 出口 A" title="Remotion 极简弹簧动效直出" localFrame={localFrame} fps={fps} />

      <div
        style={{
          background: '#FFFDF7',
          borderRadius: 28,
          padding: 20,
          boxShadow: '0 28px 70px rgba(0,0,0,0.55)',
          transform: `scale(${interpolate(pop, [0, 1], [0.88, 1])})`,
          opacity: pop,
        }}
      >
        <Img
          src={staticFile(comparisonImg)}
          style={{width: '100%', height: 610, objectFit: 'contain', borderRadius: 18}}
        />
        <div
          style={{
            marginTop: 14,
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            padding: '12px 18px',
            background: '#0F172A',
            borderRadius: 16,
          }}
        >
          <span style={{color: '#F8FAFC', fontSize: 28, fontWeight: 800}}>⚡ 实测效率对比</span>
          <span style={{color: '#FACC15', fontSize: 30, fontWeight: 900}}>2 小时 → 3 分钟</span>
        </div>
      </div>
    </div>
  );
};

/* ---------- Scene 5: 出口 2 一键同步剪映专业版（真实剪映界面特写 + 轨道标注） ---------- */
const JianyingExportScene: React.FC<{localFrame: number; fps: number; jianyingImg: string}> = ({
  localFrame,
  fps,
  jianyingImg,
}) => {
  const cardPop = spring({frame: localFrame, fps, config: {damping: 14, stiffness: 160}});
  const imgZoom = interpolate(localFrame, [0, 180], [1.0, 1.16], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });

  const callouts = [
    {label: '① 自动改好错字的字幕', top: '54%', left: '12%', color: '#FACC15', delay: 22},
    {label: '② 自动卡点的手绘配图', top: '71%', left: '44%', color: '#38BDF8', delay: 42},
    {label: '③ 切完气口的主视频', top: '86%', left: '14%', color: '#4ADE80', delay: 62},
  ];

  const chips = [
    {text: '✨ 随手加美颜', delay: 80},
    {text: '🎵 挑首背景音乐', delay: 92},
    {text: '⚡ 十几秒极速导出', delay: 104},
  ];

  return (
    <div style={{width: '100%', padding: '0 44px'}}>
      <SceneHeader tag="双出口 · 出口 B" title="一键同步剪映专业版草稿" localFrame={localFrame} fps={fps} />

      {/* Sync success banner */}
      <div
        style={{
          background: 'rgba(34, 197, 94, 0.14)',
          border: '2px solid rgba(74, 222, 128, 0.55)',
          borderRadius: 20,
          padding: '16px 24px',
          marginBottom: 22,
          opacity: cardPop,
          transform: `translateY(${interpolate(cardPop, [0, 1], [16, 0])}px)`,
        }}
      >
        <div style={{color: '#4ADE80', fontSize: 28, fontWeight: 900, marginBottom: 4}}>
          ✓ 剪映专业版实拍 · 多轨道全部自动就位
        </div>
        <div style={{color: '#CBD5E1', fontSize: 20, fontFamily: 'monospace'}}>
          E:\LenovoSoftstore\Install\JianyingPro Drafts\
        </div>
      </div>

      {/* Real Jianying Screenshot with animated callouts */}
      {jianyingImg ? (
        <div
          style={{
            background: '#161B26',
            border: '2px solid rgba(250, 204, 21, 0.45)',
            borderRadius: 24,
            padding: 12,
            marginBottom: 24,
            boxShadow: '0 26px 70px rgba(0,0,0,0.6)',
            opacity: cardPop,
          }}
        >
          <div style={{position: 'relative', overflow: 'hidden', borderRadius: 16, height: 590}}>
            <Img
              src={staticFile(jianyingImg)}
              style={{
                width: '100%',
                height: '100%',
                objectFit: 'cover',
                objectPosition: 'center bottom',
                transform: `scale(${imgZoom})`,
                transformOrigin: '45% 78%',
              }}
            />
            {callouts.map((c) => {
              const p = spring({
                frame: Math.max(0, localFrame - c.delay),
                fps,
                config: {damping: 13, stiffness: 200},
              });
              return (
                <div
                  key={c.label}
                  style={{
                    position: 'absolute',
                    top: c.top,
                    left: c.left,
                    background: 'rgba(11, 15, 23, 0.9)',
                    border: `2px solid ${c.color}`,
                    color: c.color,
                    fontSize: 24,
                    fontWeight: 900,
                    padding: '8px 18px',
                    borderRadius: 99,
                    boxShadow: '0 10px 26px rgba(0,0,0,0.65)',
                    opacity: p,
                    transform: `scale(${interpolate(p, [0, 1], [0.72, 1])})`,
                  }}
                >
                  {c.label}
                </div>
              );
            })}
          </div>
        </div>
      ) : null}

      {/* 3 perk pills */}
      <div style={{display: 'flex', justifyContent: 'center', gap: 14, flexWrap: 'wrap'}}>
        {chips.map((item) => {
          const p = spring({
            frame: Math.max(0, localFrame - item.delay),
            fps,
            config: {damping: 14, stiffness: 180},
          });
          return (
            <div
              key={item.text}
              style={{
                background: '#161B26',
                border: '1px solid rgba(148,163,184,0.3)',
                borderRadius: 999,
                padding: '14px 24px',
                color: '#F8FAFC',
                fontSize: 26,
                fontWeight: 800,
                opacity: p,
                transform: `translateY(${interpolate(p, [0, 1], [14, 0])}px)`,
              }}
            >
              {item.text}
            </div>
          );
        })}
      </div>
    </div>
  );
};

/* ---------- Scene 6: 结尾互动 CTA ---------- */
const CtaPollScene: React.FC<{localFrame: number; fps: number; coverImg: string}> = ({
  localFrame,
  fps,
  coverImg,
}) => {
  const options = ['1. 写稿没灵感', '2. 剪气口太累', '3. 改字幕抓狂'];
  const enter = spring({frame: localFrame, fps, config: {damping: 15, stiffness: 150}});

  return (
    <div style={{width: '100%', padding: '0 44px'}}>
      <SceneHeader tag="💬 评论区告诉我" title="你做视频最头疼哪一步？" localFrame={localFrame} fps={fps} />

      <div
        style={{
          background: '#161B26',
          border: '1px solid rgba(250, 204, 21, 0.35)',
          borderRadius: 28,
          padding: 30,
          display: 'flex',
          flexDirection: 'column',
          gap: 18,
          opacity: enter,
          transform: `scale(${interpolate(enter, [0, 1], [0.92, 1])})`,
          boxShadow: '0 26px 70px rgba(0,0,0,0.55)',
        }}
      >
        <div style={{display: 'flex', gap: 22, alignItems: 'center', marginBottom: 8}}>
          <Img
            src={staticFile(coverImg)}
            style={{width: 150, height: 200, objectFit: 'cover', borderRadius: 16, flexShrink: 0}}
          />
          <div>
            <div style={{color: '#FDE047', fontSize: 26, fontWeight: 800, marginBottom: 10}}>
              ⭐ 先点赞收藏，免得找不到
            </div>
            <div style={{color: '#E2E8F0', fontSize: 30, fontWeight: 700, lineHeight: 1.4}}>
              人多的话，下期直接把整套本地 AI 剪辑工作台拆开讲！
            </div>
          </div>
        </div>

        {options.map((opt, i) => {
          const p = spring({
            frame: Math.max(0, localFrame - (16 + i * 14)),
            fps,
            config: {damping: 13, stiffness: 190},
          });
          return (
            <div
              key={opt}
              style={{
                background: '#0F172A',
                border: '1px solid rgba(56, 189, 248, 0.4)',
                borderRadius: 18,
                padding: '20px 26px',
                color: '#F8FAFC',
                fontSize: 34,
                fontWeight: 800,
                opacity: p,
                transform: `translateY(${interpolate(p, [0, 1], [16, 0])}px)`,
              }}
            >
              {opt}
            </div>
          );
        })}
      </div>
    </div>
  );
};

/* ---------- Bottom Caption Bar ---------- */
const CaptionBar: React.FC<{caption?: DemoCaptionItem; frame: number; fps: number}> = ({
  caption,
  frame,
  fps,
}) => {
  if (!caption) return null;
  const local = Math.max(0, frame - caption.startFrame);
  const pop = spring({frame: local, fps, config: {damping: 18, stiffness: 260}});

  const renderText = () => {
    const hl = caption.highlight?.trim();
    if (!hl || !caption.text.includes(hl)) {
      return caption.text;
    }
    const idx = caption.text.indexOf(hl);
    return (
      <>
        {caption.text.slice(0, idx)}
        <span style={{color: '#FACC15'}}>{hl}</span>
        {caption.text.slice(idx + hl.length)}
      </>
    );
  };

  return (
    <div
      style={{
        position: 'absolute',
        left: 48,
        right: 48,
        bottom: 230,
        display: 'flex',
        justifyContent: 'center',
        opacity: pop,
        transform: `translateY(${interpolate(pop, [0, 1], [14, 0])}px)`,
      }}
    >
      <div
        style={{
          background: 'rgba(15, 23, 42, 0.88)',
          border: '1px solid rgba(148, 163, 184, 0.25)',
          padding: '18px 30px',
          borderRadius: 20,
          color: '#FFFFFF',
          fontSize: 44,
          fontWeight: 900,
          textAlign: 'center',
          lineHeight: 1.35,
          textShadow: '0 3px 12px rgba(0,0,0,0.65)',
          boxShadow: '0 14px 36px rgba(0,0,0,0.45)',
        }}
      >
        {renderText()}
      </div>
    </div>
  );
};

export const ProductDemoVideo: React.FC<ProductDemoProps> = (props) => {
  const frame = useCurrentFrame();
  const {fps, durationInFrames} = useVideoConfig();

  const activeScene: DemoSceneRange =
    props.scenes.find((s) => frame >= s.startFrame && frame < s.endFrame) ||
    props.scenes[props.scenes.length - 1] || {id: 'hook', startFrame: 0, endFrame: durationInFrames};

  const localFrame = Math.max(0, frame - activeScene.startFrame);
  const activeCaption = props.captions.find((c) => frame >= c.startFrame && frame < c.endFrame);
  const progressPct = Math.min(100, (frame / Math.max(1, durationInFrames - 1)) * 100);

  return (
    <AbsoluteFill
      style={{
        backgroundColor: '#0B0F17',
        backgroundImage:
          'radial-gradient(rgba(148, 163, 184, 0.14) 1.5px, transparent 1.5px)',
        backgroundSize: '36px 36px',
        fontFamily: FONT_STACK,
        display: 'flex',
        flexDirection: 'column',
        justifyContent: 'flex-start',
        paddingTop: 150,
      }}
    >
      {/* Top thin progress bar */}
      <div
        style={{
          position: 'absolute',
          top: 0,
          left: 0,
          right: 0,
          height: 8,
          background: 'rgba(255,255,255,0.08)',
        }}
      >
        <div
          style={{
            height: '100%',
            width: `${progressPct}%`,
            background: 'linear-gradient(90deg, #38BDF8, #FACC15)',
          }}
        />
      </div>

      {/* Audio track */}
      {props.audioSrc ? <Audio src={staticFile(props.audioSrc)} /> : null}

      {/* Active Scene */}
      {activeScene.id === 'hook' && (
        <HookTimelineScene
          localFrame={localFrame}
          fps={fps}
          title={props.title}
          badgeText={props.badgeText}
          jianyingImg={props.assets.jianying}
        />
      )}
      {activeScene.id === 'ideation' && (
        <IdeationAssetsScene localFrame={localFrame} fps={fps} assets={props.assets} />
      )}
      {activeScene.id === 'director' && <DirectorProofreadScene localFrame={localFrame} fps={fps} />}
      {activeScene.id === 'remotion' && (
        <RemotionExportScene localFrame={localFrame} fps={fps} comparisonImg={props.assets.comparison} />
      )}
      {activeScene.id === 'jianying' && (
        <JianyingExportScene localFrame={localFrame} fps={fps} jianyingImg={props.assets.jianying} />
      )}
      {activeScene.id === 'cta' && (
        <CtaPollScene localFrame={localFrame} fps={fps} coverImg={props.assets.cover} />
      )}

      {/* Synchronized bottom captions */}
      <CaptionBar caption={activeCaption} frame={frame} fps={fps} />
    </AbsoluteFill>
  );
};
