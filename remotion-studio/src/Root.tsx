import React from 'react';
import {Composition, Still} from 'remotion';
import {TalkingHeadVideo} from './TalkingHeadVideo';
import {ProductDemoVideo} from './ProductDemoVideo';
import {CoverStill} from './CoverStill';
import {ScreenFocusCard, type ScreenFocusCardProps} from './overlays/ScreenFocusCard';
import {DocHighlightCard, type DocHighlightCardProps} from './overlays/DocHighlightCard';
import {SplitCompareCard, type SplitCompareCardProps} from './overlays/SplitCompareCard';
import {CustomVibeScene, type CustomVibeSceneProps} from './overlays/CustomVibeScene';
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
    </>
  );
};
