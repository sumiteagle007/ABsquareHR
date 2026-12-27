export const FPS = 30;

export type HookId = "hook1" | "hook2" | "hook3";
export type FormatId = "16x9" | "4x5" | "9x16";

export const HOOKS: Record<HookId, string> = {
  hook1: "Night shift ends at 2am. Does attendance still split across two days?",
  hook2: "Worked hours are not the same as net production hours.",
  hook3: "Shifts, breaks, and RCM targets should not live in five spreadsheets.",
};

export type Beat = {
  id: string;
  clip: string;
  startFromSec: number;
  durationSec: number;
  caption: string;
  zoom: number;
  originX: number;
  originY: number;
  focusX: number;
  focusY: number;
  focusW: number;
  focusH: number;
  mobile?: boolean;
  playbackRate?: number;
};

export const HOOK_OPENERS: Record<HookId, Pick<Beat, "clip" | "startFromSec" | "playbackRate" | "focusX" | "focusY" | "focusW" | "focusH">> = {
  hook1: {
    clip: "01-night-shift.webm",
    startFromSec: 3.6,
    focusX: 250,
    focusY: 270,
    focusW: 1190,
    focusH: 300,
  },
  hook2: {
    clip: "09-production.webm",
    startFromSec: 3.2,
    playbackRate: 0.68,
    focusX: 280,
    focusY: 160,
    focusW: 1120,
    focusH: 280,
  },
  hook3: {
    clip: "05-team-attendance.webm",
    startFromSec: 6.2,
    playbackRate: 0.42,
    focusX: 250,
    focusY: 450,
    focusW: 1190,
    focusH: 200,
  },
};

export const MASTER_BEATS: Beat[] = [
  {
    id: "hook",
    clip: "01-night-shift.webm",
    startFromSec: 3.6,
    durationSec: 3,
    caption: "",
    zoom: 1.12,
    originX: 50,
    originY: 48,
    focusX: 250,
    focusY: 270,
    focusW: 1190,
    focusH: 300,
  },
  {
    id: "dashboard",
    clip: "02-dashboard-punch.webm",
    startFromSec: 4.4,
    durationSec: 5,
    caption: "One place for today’s duty",
    zoom: 1.1,
    originX: 62,
    originY: 32,
    focusX: 270,
    focusY: 150,
    focusW: 1160,
    focusH: 280,
    playbackRate: 0.68,
  },
  {
    id: "roster",
    clip: "03-roster.webm",
    startFromSec: 4.0,
    durationSec: 5,
    caption: "Overnight stays on one date",
    zoom: 1.08,
    originX: 42,
    originY: 70,
    focusX: 250,
    focusY: 400,
    focusW: 1190,
    focusH: 400,
    playbackRate: 0.5,
  },
  {
    id: "break",
    clip: "04-break.webm",
    startFromSec: 2.8,
    durationSec: 5,
    caption: "Breaks and presence, live",
    zoom: 1.1,
    originX: 100,
    originY: 0,
    focusX: 280,
    focusY: 150,
    focusW: 1140,
    focusH: 360,
  },
  {
    id: "team",
    clip: "05-team-attendance.webm",
    startFromSec: 6.2,
    durationSec: 5,
    caption: "Night out at 02:04. Still present.",
    zoom: 1.12,
    originX: 64,
    originY: 58,
    focusX: 250,
    focusY: 450,
    focusW: 1190,
    focusH: 200,
    playbackRate: 0.42,
  },
  {
    id: "org",
    clip: "06-org-chart.webm",
    startFromSec: 4.8,
    durationSec: 4,
    caption: "Search the live org chart",
    zoom: 1.08,
    originX: 46,
    originY: 52,
    focusX: 270,
    focusY: 130,
    focusW: 900,
    focusH: 700,
  },
  {
    id: "assets",
    clip: "07-assets.webm",
    startFromSec: 5.0,
    durationSec: 3.5,
    caption: "Serial numbers stay with the asset",
    zoom: 1.08,
    originX: 42,
    originY: 36,
    focusX: 270,
    focusY: 150,
    focusW: 1140,
    focusH: 340,
    playbackRate: 0.82,
  },
  {
    id: "inbox",
    clip: "08-inbox.webm",
    startFromSec: 4.0,
    durationSec: 4,
    caption: "Approve the request in one click",
    zoom: 1.1,
    originX: 78,
    originY: 28,
    focusX: 250,
    focusY: 0,
    focusW: 1190,
    focusH: 560,
    playbackRate: 1,
  },
  {
    id: "production",
    clip: "09-production.webm",
    startFromSec: 3.2,
    durationSec: 7,
    caption: "Net hours. Real efficiency.",
    zoom: 1.12,
    originX: 40,
    originY: 30,
    focusX: 280,
    focusY: 160,
    focusW: 1120,
    focusH: 280,
    playbackRate: 0.68,
  },
  {
    id: "mobile",
    clip: "10-mobile.webm",
    startFromSec: 3.2,
    durationSec: 5.5,
    caption: "Same duty flow on mobile",
    zoom: 1,
    originX: 50,
    originY: 40,
    focusX: 0,
    focusY: 0,
    focusW: 390,
    focusH: 844,
    mobile: true,
    playbackRate: 0.9,
  },
];

export const CTA_SEC = 5;

export const CUTDOWN_BEATS: Beat[] = [
  MASTER_BEATS[0],
  { ...MASTER_BEATS[1], durationSec: 3.2 },
  { ...MASTER_BEATS[4], durationSec: 3.6 },
  { ...MASTER_BEATS[8], durationSec: 4.2 },
];

export const CUTDOWN_CTA_SEC = 4;

export function beatFrames(beats: Beat[], ctaSec: number): number {
  const body = beats.reduce((sum, beat) => sum + Math.round(beat.durationSec * FPS), 0);
  return body + Math.round(ctaSec * FPS);
}
