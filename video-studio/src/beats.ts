export const FPS = 30;

export type HookId = "hook1" | "hook2" | "hook3";
export type FormatId = "16x9" | "4x5" | "9x16";

export const HOOKS: Record<HookId, string> = {
  hook1: "Night shift ends at 2 a.m. Does attendance still split across two days?",
  hook2: "Worked hours are not the same as net production hours.",
  hook3: "Shifts, breaks, and RCM targets should not live in five spreadsheets.",
};

export const INTRO_LINE = "Meet ABsquareHR. One workspace for attendance, shifts, and production hours.";
export const CUTDOWN_INTRO_LINE = "Meet ABsquareHR.";

export type Beat = {
  id: string;
  clip: string;
  startFromSec: number;
  durationSec: number;
  caption: string;
  voice: string;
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

export const INTRO_SEC = 6;
export const CUTDOWN_INTRO_SEC = 2.2;

export const MASTER_BEATS: Beat[] = [
  {
    id: "hook",
    clip: "01-night-shift.webm",
    startFromSec: 3.6,
    durationSec: 5.4,
    caption: "",
    voice: "hook1",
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
    durationSec: 4,
    caption: "Employees punch in from one duty card for today’s shift.",
    voice: "dashboard",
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
    caption: "Overnight assignments stay on a single duty date, even after midnight.",
    voice: "roster",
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
    durationSec: 4.2,
    caption: "Breaks stay on the live duty, so presence stays accurate.",
    voice: "break",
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
    caption: "Punch out at 2:04 a.m. The night shift is still marked present.",
    voice: "team",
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
    durationSec: 4.6,
    caption: "Search the live org chart and see reporting lines in one place.",
    voice: "org",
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
    durationSec: 4.4,
    caption: "Issued devices keep their serial numbers attached to the asset.",
    voice: "assets",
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
    caption: "Managers approve a waiting request in one click.",
    voice: "inbox",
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
    durationSec: 6.6,
    caption: "ABsquareHR subtracts breaks, training, and downtime from worked hours to show net production hours.",
    voice: "production",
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
    durationSec: 4.5,
    caption: "The same duty flow runs on mobile.",
    voice: "mobile",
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

export const CTA_SEC = 4.5;
export const CTA_LINE = "Book a live walkthrough at hrms.joinabsquare.com.";

export const CUTDOWN_BEATS: Beat[] = [
  { ...MASTER_BEATS[0], durationSec: 5 },
  {
    ...MASTER_BEATS[1],
    durationSec: 2.6,
    caption: "One duty card for today’s shift.",
    voice: "dashboard_cut",
  },
  {
    ...MASTER_BEATS[4],
    durationSec: 3.6,
    caption: "Punch out at 2:04 a.m. Still present.",
    voice: "team_cut",
  },
  {
    ...MASTER_BEATS[8],
    durationSec: 3.8,
    caption: "Net hours after breaks, training, and downtime.",
    voice: "production_cut",
  },
];

export const CUTDOWN_CTA_SEC = 2.2;
export const CUTDOWN_CTA_LINE = "Book a live walkthrough.";

export function beatFrames(beats: Beat[], ctaSec: number, introSec: number): number {
  const body = beats.reduce((sum, beat) => sum + Math.round(beat.durationSec * FPS), 0);
  return Math.round(introSec * FPS) + body + Math.round(ctaSec * FPS);
}
