import React from 'react';
import {Composition, Still} from 'remotion';
import {TalkingHeadVideo} from './TalkingHeadVideo';
import {ProductDemoVideo} from './ProductDemoVideo';
import {CoverStill} from './CoverStill';
import {ScreenFocusCard, type ScreenFocusCardProps} from './overlays/ScreenFocusCard';
import {DocHighlightCard, type DocHighlightCardProps} from './overlays/DocHighlightCard';
import {SplitCompareCard, type SplitCompareCardProps} from './overlays/SplitCompareCard';
import {CustomVibeScene, type CustomVibeSceneProps} from './overlays/CustomVibeScene';
import {
  EditorialStage16x9,
  EditorialVerticalWrap9x16,
  type EditorialStageProps,
  type EditorialVerticalWrapProps,
} from './EditorialStage16x9';
import defaultProps from './defaultProps.json';
import demoDefaultProps from './demoDefaultProps.json';
import type {CoverStillProps, TalkingHeadProps} from './types';
import type {ProductDemoProps} from './demoTypes';

export const RemotionRoot: React.FC = () => {
  const talkingProps = defaultProps as TalkingHeadProps;
  const demoProps = demoDefaultProps as ProductDemoProps;
  const defaultCoverXhs: CoverStillProps = {
    variant: 'xhs',
    coverSrc: '',
    eyebrow: '实用效率工作流',
    line1: '一个人也能搭的',
    line2Prefix: '',
    line2Accent: 'AI',
    line2Suffix: ' 自媒体工作台',
    subtitle: '记灵感 · 写脚本 · 自动切气口 · 一键出片',
    footerText: '开源免费 · 适配主流 AI 助手',
    footerBadge: '3 分钟上手',
  };
  const defaultCoverDouyin: CoverStillProps = {
    ...defaultCoverXhs,
    variant: 'douyin',
  };

  return (
    <>
      <Composition
        id="TalkingHead"
        component={TalkingHeadVideo as unknown as React.FC<Record<string, unknown>>}
        durationInFrames={Math.max(30, talkingProps.durationInFrames || 300)}
        fps={talkingProps.fps || 30}
        width={1080}
        height={1920}
        defaultProps={talkingProps as unknown as Record<string, unknown>}
        calculateMetadata={({props: incomingProps}) => {
          const p = incomingProps as unknown as TalkingHeadProps;
          return {
            durationInFrames: Math.max(30, Number(p.durationInFrames) || 300),
            fps: Number(p.fps) || 30,
          };
        }}
      />
      <Composition
        id="ProductDemo"
        component={ProductDemoVideo as unknown as React.FC<Record<string, unknown>>}
        durationInFrames={Math.max(30, demoProps.durationInFrames || 1500)}
        fps={demoProps.fps || 30}
        width={1080}
        height={1920}
        defaultProps={demoProps as unknown as Record<string, unknown>}
        calculateMetadata={({props: incomingProps}) => {
          const p = incomingProps as unknown as ProductDemoProps;
          return {
            durationInFrames: Math.max(30, Number(p.durationInFrames) || 1500),
            fps: Number(p.fps) || 30,
          };
        }}
      />
      <Still
        id="CoverXHS"
        component={CoverStill as unknown as React.FC<Record<string, unknown>>}
        width={1080}
        height={1440}
        defaultProps={defaultCoverXhs as unknown as Record<string, unknown>}
      />
      <Still
        id="CoverDouyin"
        component={CoverStill as unknown as React.FC<Record<string, unknown>>}
        width={1080}
        height={1920}
        defaultProps={defaultCoverDouyin as unknown as Record<string, unknown>}
      />
      {/* Media Desk V2 透明通道动效贴片组件（导出 ProRes 4444 .mov 叠加剪映/FFmpeg） */}
      <Composition
        id="OverlayScreenFocus"
        component={ScreenFocusCard as unknown as React.FC<Record<string, unknown>>}
        durationInFrames={120}
        fps={30}
        width={1080}
        height={1920}
        defaultProps={
          {
            style: 'studio-light',
            windowTitle: 'storyboard.html',
            badge: '局部聚焦',
            caption: '精准裁切放大核心操作区，告别小字全屏录屏',
            focusBox: {x: 0.14, y: 0.18, w: 0.72, h: 0.46},
            zoomTo: 1.42,
            durationInFrames: 120,
            fps: 30,
          } satisfies ScreenFocusCardProps as unknown as Record<string, unknown>
        }
        calculateMetadata={({props: incoming}) => {
          const p = incoming as unknown as ScreenFocusCardProps;
          return {
            durationInFrames: Math.max(30, Number(p.durationInFrames) || 120),
            fps: Number(p.fps) || 30,
          };
        }}
      />
      <Composition
        id="OverlayDocHighlight"
        component={DocHighlightCard as unknown as React.FC<Record<string, unknown>>}
        durationInFrames={110}
        fps={30}
        width={1080}
        height={1920}
        defaultProps={
          {
            style: 'studio-light',
            windowTitle: 'style_contract.md',
            tag: '核心协议',
            durationInFrames: 110,
            fps: 30,
          } satisfies DocHighlightCardProps as unknown as Record<string, unknown>
        }
        calculateMetadata={({props: incoming}) => {
          const p = incoming as unknown as DocHighlightCardProps;
          return {
            durationInFrames: Math.max(30, Number(p.durationInFrames) || 110),
            fps: Number(p.fps) || 30,
          };
        }}
      />
      <Composition
        id="OverlaySplitCompare"
        component={SplitCompareCard as unknown as React.FC<Record<string, unknown>>}
        durationInFrames={120}
        fps={30}
        width={1080}
        height={1920}
        defaultProps={
          {
            style: 'studio-light',
            badge: '效率实测对比',
            durationInFrames: 120,
            fps: 30,
          } satisfies SplitCompareCardProps as unknown as Record<string, unknown>
        }
        calculateMetadata={({props: incoming}) => {
          const p = incoming as unknown as SplitCompareCardProps;
          return {
            durationInFrames: Math.max(30, Number(p.durationInFrames) || 120),
            fps: Number(p.fps) || 30,
          };
        }}
      />
      <Composition
        id="OverlayCustomVibe"
        component={CustomVibeScene as unknown as React.FC<Record<string, unknown>>}
        durationInFrames={120}
        fps={30}
        width={1080}
        height={1920}
        defaultProps={
          {
            style: 'minimal-dark',
            title: 'AGY Custom Vibe Scene',
            durationInFrames: 120,
            fps: 30,
          } satisfies CustomVibeSceneProps as unknown as Record<string, unknown>
        }
        calculateMetadata={({props: incoming}) => {
          const p = incoming as unknown as CustomVibeSceneProps;
          return {
            durationInFrames: Math.max(30, Number(p.durationInFrames) || 120),
            fps: Number(p.fps) || 30,
          };
        }}
      />
      {/* Media Desk V3 16:9 横屏视觉舞台（硅基老友风 + 十字路口拼贴风）与 9:16 竖屏黑底套壳 */}
      <Composition
        id="EditorialStage16x9"
        component={EditorialStage16x9 as unknown as React.FC<Record<string, unknown>>}
        durationInFrames={420}
        fps={30}
        width={1920}
        height={1080}
        defaultProps={
          {
            fps: 30,
            durationInFrames: 420,
            beats: [
              {start: 0.0, end: 2.0, bg: 'dark', scene_mode: 'circle_pip_stage', prop: 'hero_card', headline: 'H100', subhead: 'NVIDIA · 算力与模型生态', tag: '¥200,000+', caption: '我差点没发现，换个思路省下这么多'},
              {start: 2.0, end: 4.0, bg: 'paper', scene_mode: 'circle_pip_stage', prop: 'calendar_flip', label: '前几天', sub: '换了订阅套餐', caption: '前几天，我把 GPT Pro 20X 退了'},
              {start: 4.0, end: 6.0, bg: 'paper', scene_mode: 'circle_pip_stage', prop: 'stamp_card', card_title: 'GPT Pro', tier: '20X', stamp: '× 已退订', caption: '直接把原来的 20X 套餐退订了'},
              {start: 6.0, end: 8.0, bg: 'paper', scene_mode: 'circle_pip_stage', prop: 'arrow_compare', old_title: 'GPT Pro', old_stamp: '× 已退订', new_title: 'Gemini Ultra', new_sub: '20X 额度 · Flow / Veo / Agent 全打通', new_highlight: '升级方案已激活', badge: 'Ultra 20X', caption: '换成了 Gemini Ultra 20X 套餐'},
              {start: 8.0, end: 10.0, bg: 'paper', scene_mode: 'circle_pip_stage', prop: 'thought_bubble', caption: '本来以为，只是换个大模型'},
              {start: 10.0, end: 12.0, bg: 'forest', scene_mode: 'infographic_corner_pip', prop: 'infographic_collage', pills: ['故事', '低门槛'], step_from: 'Seedance 2.0', step_to: 'Seedance 2.5', collage_label: '多轨动效工作流', caption: '其实它是一整套视频与 Agent 生态'},
              {start: 12.0, end: 14.0, bg: 'dark', scene_mode: 'spotlight_doc', prop: 'spotlight_doc', doc_url: 'one.google.com/ai-ultra', doc_heading: 'Google AI Ultra · 隐藏权益清单', caption: '仔细一研究才发现，它根本不只是模型'},
            ],
          } satisfies EditorialStageProps as unknown as Record<string, unknown>
        }
        calculateMetadata={({props: incoming}) => {
          const p = incoming as unknown as EditorialStageProps;
          return {
            durationInFrames: Math.max(30, Number(p.durationInFrames) || 420),
            fps: Number(p.fps) || 30,
          };
        }}
      />
      <Composition
        id="EditorialVerticalWrap9x16"
        component={EditorialVerticalWrap9x16 as unknown as React.FC<Record<string, unknown>>}
        durationInFrames={420}
        fps={30}
        width={1080}
        height={1920}
        defaultProps={
          {
            fps: 30,
            durationInFrames: 420,
            titleLine1: '退掉 GPT Pro 20X 后',
            titleLine2: '我发现了更狠的 AI 玩法',
            footerTag: 'Media Desk V3 · Remotion 横屏动效实测',
            beats: [
              {start: 0.0, end: 2.0, bg: 'dark', scene_mode: 'circle_pip_stage', prop: 'hero_card', headline: 'H100', subhead: 'NVIDIA · 算力与模型生态', tag: '¥200,000+', caption: '我差点没发现，换个思路省下这么多'},
              {start: 2.0, end: 4.0, bg: 'paper', scene_mode: 'circle_pip_stage', prop: 'calendar_flip', label: '前几天', sub: '换了订阅套餐', caption: '前几天，我把 GPT Pro 20X 退了'},
              {start: 4.0, end: 6.0, bg: 'paper', scene_mode: 'circle_pip_stage', prop: 'stamp_card', card_title: 'GPT Pro', tier: '20X', stamp: '× 已退订', caption: '直接把原来的 20X 套餐退订了'},
              {start: 6.0, end: 8.0, bg: 'paper', scene_mode: 'circle_pip_stage', prop: 'arrow_compare', old_title: 'GPT Pro', old_stamp: '× 已退订', new_title: 'Gemini Ultra', new_sub: '20X 额度 · Flow / Veo / Agent 全打通', new_highlight: '升级方案已激活', badge: 'Ultra 20X', caption: '换成了 Gemini Ultra 20X 套餐'},
              {start: 8.0, end: 10.0, bg: 'paper', scene_mode: 'circle_pip_stage', prop: 'thought_bubble', caption: '本来以为，只是换个大模型'},
              {start: 10.0, end: 12.0, bg: 'forest', scene_mode: 'infographic_corner_pip', prop: 'infographic_collage', pills: ['故事', '低门槛'], step_from: 'Seedance 2.0', step_to: 'Seedance 2.5', collage_label: '多轨动效工作流', caption: '其实它是一整套视频与 Agent 生态'},
              {start: 12.0, end: 14.0, bg: 'dark', scene_mode: 'spotlight_doc', prop: 'spotlight_doc', doc_url: 'one.google.com/ai-ultra', doc_heading: 'Google AI Ultra · 隐藏权益清单', caption: '仔细一研究才发现，它根本不只是模型'},
            ],
          } satisfies EditorialVerticalWrapProps as unknown as Record<string, unknown>
        }
        calculateMetadata={({props: incoming}) => {
          const p = incoming as unknown as EditorialVerticalWrapProps;
          return {
            durationInFrames: Math.max(30, Number(p.durationInFrames) || 420),
            fps: Number(p.fps) || 30,
          };
        }}
      />
    </>
  );
};
