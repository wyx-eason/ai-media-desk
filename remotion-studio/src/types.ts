export interface CutSegment {
  startFrame: number;
  zoom: number;
}

export interface CaptionItem {
  text: string;
  startFrame: number;
  endFrame: number;
  highlight?: string;
}

export interface BrollItem {
  imageSrc: string;
  label: string;
  startFrame: number;
  durationFrames: number;
}

export interface TalkingHeadProps {
  title: string;
  badgeText: string;
  videoSrc: string;
  fps: number;
  durationInFrames: number;
  cuts: CutSegment[];
  captions: CaptionItem[];
  brolls: BrollItem[];
}

export interface CoverStillProps {
  variant: 'xhs' | 'douyin';
  coverSrc?: string;
  eyebrow?: string;
  line1?: string;
  line2Prefix?: string;
  line2Accent?: string;
  line2Suffix?: string;
  subtitle?: string;
  footerText?: string;
  footerBadge?: string;
}
