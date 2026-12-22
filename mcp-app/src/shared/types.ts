export type StyleKind = 'quick' | 'engine' | 'funny' | 'stick' | 'story' | 'doc' | 'motivation' | 'long';

export interface ReelStyle {
  id: string;
  title: string;
  kind: StyleKind;
  skill: string;
  description: string;
  /** extra direction added to the chat prompt, e.g. comedy rules for funny styles */
  brief?: string;
  example?: Record<string, unknown>;
}

export interface RecentVideo {
  video: string;
  videoPath: string;
  name: string;
  skill: string;
  thumb?: string;
  thumbDataUrl?: string;
  sheet?: string;
  publishFile?: string;
  mtime: number;
  sizeBytes: number;
}

export interface RenderJobStatus {
  id: string;
  skill: string;
  name: string;
  state: 'running' | 'finishing' | 'done' | 'failed';
  seconds: number;
  logTail: string[];
  video?: string;
  thumbDataUrl?: string;
  error?: string;
}

export interface StudioState {
  outdir: string;
  styles: ReelStyle[];
  recent: RecentVideo[];
  activeJobs: RenderJobStatus[];
  /** the Italiano switch in ReelCraft's top bar: every text and voiceover in Italian */
  italian?: { on: boolean; voice: string };
}
