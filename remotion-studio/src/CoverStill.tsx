import React from 'react';
import {AbsoluteFill, Img, staticFile} from 'remotion';
import type {CoverStillProps} from './types';

const resolveCoverSrc = (src?: string): string => {
  if (!src) return '';
  if (src.startsWith('http://') || src.startsWith('https://') || src.startsWith('data:')) {
    return src;
  }
  return staticFile(src.replace(/^\/+/, ''));
};

export const CoverStill: React.FC<CoverStillProps> = ({
  variant = 'xhs',
  coverSrc = '',
  eyebrow = '实用效率工作流',
  line1 = '一个人也能搭的',
  line2Prefix = '',
  line2Accent = 'AI',
  line2Suffix = ' 自媒体工作台',
  subtitle = '记灵感 · 写脚本 · 自动切气口 · 一键出片',
  footerText = '开源免费 · 适配主流 AI 助手',
  footerBadge = '3 分钟上手',
}) => {
  const isDouyin = variant === 'douyin';
  const resolvedCover = resolveCoverSrc(coverSrc);

  return (
    <AbsoluteFill
      style={{
        backgroundColor: '#F5F1EB',
        fontFamily: '"Noto Sans SC", "PingFang SC", "Microsoft YaHei", sans-serif',
        overflow: 'hidden',
      }}
    >
      {resolvedCover ? (
        <Img
          src={resolvedCover}
          style={{
            position: 'absolute',
            inset: 0,
            width: '100%',
            height: '100%',
            objectFit: 'cover',
            objectPosition: isDouyin ? 'center 62%' : 'center 68%',
            filter: 'contrast(1.04) saturate(1.06)',
          }}
        />
      ) : (
        <AbsoluteFill
          style={{
            background: 'linear-gradient(155deg, #FAF6F0 0%, #EFE6DA 52%, #E2D4C3 100%)',
          }}
        />
      )}

      <div
        style={{
          position: 'absolute',
          top: 0,
          left: 0,
          right: 0,
          height: isDouyin ? '44%' : '46%',
          background:
            'linear-gradient(180deg, rgba(249,246,240,0.94) 0%, rgba(249,246,240,0.82) 55%, rgba(249,246,240,0) 100%)',
        }}
      />

      <div
        style={{
          position: 'absolute',
          bottom: 0,
          left: 0,
          right: 0,
          height: '22%',
          background: 'linear-gradient(0deg, rgba(15,18,24,0.48) 0%, rgba(15,18,24,0) 100%)',
        }}
      />

      <div
        style={{
          position: 'absolute',
          top: isDouyin ? 132 : 84,
          left: 72,
          right: 72,
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'flex-start',
        }}
      >
        <div
          style={{
            display: 'inline-flex',
            alignItems: 'center',
            gap: 12,
            marginBottom: 24,
          }}
        >
          <div
            style={{
              width: 12,
              height: 12,
              borderRadius: 99,
              backgroundColor: '#D95D39',
            }}
          />
          <span
            style={{
              fontSize: 30,
              fontWeight: 700,
              letterSpacing: 3,
              color: '#57534E',
            }}
          >
            {eyebrow}
          </span>
        </div>

        <div
          style={{
            borderLeft: '10px solid #D95D39',
            paddingLeft: 30,
            display: 'flex',
            flexDirection: 'column',
            gap: 10,
          }}
        >
          <div
            style={{
              fontSize: isDouyin ? 104 : 96,
              fontWeight: 900,
              color: '#14171F',
              lineHeight: 1.12,
              letterSpacing: -2,
            }}
          >
            {line1}
          </div>
          <div
            style={{
              fontSize: isDouyin ? 104 : 96,
              fontWeight: 900,
              color: '#14171F',
              lineHeight: 1.12,
              letterSpacing: -2,
            }}
          >
            {line2Prefix}
            <span style={{color: '#D95D39'}}>{line2Accent}</span>
            {line2Suffix}
          </div>
        </div>

        <div
          style={{
            marginTop: 28,
            paddingLeft: 40,
            fontSize: isDouyin ? 40 : 37,
            fontWeight: 500,
            color: '#44403C',
            letterSpacing: 1,
          }}
        >
          {subtitle}
        </div>
      </div>

      <div
        style={{
          position: 'absolute',
          bottom: isDouyin ? 110 : 54,
          left: 72,
          right: 72,
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          padding: '22px 34px',
          borderRadius: 24,
          background: 'rgba(20, 23, 31, 0.72)',
          backdropFilter: 'blur(18px)',
          border: '1px solid rgba(255, 255, 255, 0.16)',
          boxShadow: '0 20px 50px rgba(0, 0, 0, 0.35)',
        }}
      >
        <div style={{color: '#F5F5F4', fontSize: 32, fontWeight: 700, letterSpacing: 0.5}}>
          {footerText}
        </div>
        <div
          style={{
            background: '#D95D39',
            color: '#FFFFFF',
            fontSize: 30,
            fontWeight: 900,
            padding: '10px 24px',
            borderRadius: 99,
            letterSpacing: 0.5,
            flexShrink: 0,
          }}
        >
          {footerBadge}
        </div>
      </div>
    </AbsoluteFill>
  );
};
