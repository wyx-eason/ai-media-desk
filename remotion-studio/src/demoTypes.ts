export interface DemoCaptionItem {
  text: string;
  startFrame: number;
  endFrame: number;
  highlight?: string;
}

export interface DemoSceneRange {
  id: 'hook' | 'ideation' | 'director' | 'remotion' | 'jianying' | 'cta';
  startFrame: number;
  endFrame: number;
}

export interface ProductDemoProps {
  title: string;
  badgeText: string;
  audioSrc: string;
  fps: number;
  durationInFrames: number;
  scenes: DemoSceneRange[];
  captions: DemoCaptionItem[];
  assets: {
    cover: string;
    workflow: string;
    comparison: string;
    storyboard: string;
    jianying: string;
  };
}
