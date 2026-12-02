import React from 'react';
import {Composition, Still} from 'remotion';
import {TalkingHeadVideo} from './TalkingHeadVideo';
import {ProductDemoVideo} from './ProductDemoVideo';
import {CoverStill} from './CoverStill';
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
    </>
  );
};
