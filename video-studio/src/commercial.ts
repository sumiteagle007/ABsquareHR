import type { FormatId } from "./beats";

export const COMMERCIAL_FPS = 30;

export type CommercialBeat = {
  id: string;
  durationSec: number;
  voice: string;
  caption: string;
};

export const COMMERCIAL_BEATS: CommercialBeat[] = [
  {
    id: "intro",
    durationSec: 6.6,
    voice: "c_intro",
    caption: "Still running 24/7 shifts and payroll across five spreadsheets?",
  },
  {
    id: "command",
    durationSec: 7.4,
    voice: "c_command",
    caption: "One unified workspace for every shift, punch, break, and approval.",
  },
  {
    id: "shifts",
    durationSec: 9.2,
    voice: "c_shifts",
    caption: "Overnight shifts stay on one workday. Breaks, leaves, and rosters sync automatically.",
  },
  {
    id: "people",
    durationSec: 8.2,
    voice: "c_people",
    caption: "One source of truth from hiring and asset tracking to your live org chart.",
  },
  {
    id: "payroll",
    durationSec: 11.6,
    voice: "c_payroll",
    caption: "Lock payroll with Maker-Checker TOTP MFA, EPF, ESI, PT, and Form 24Q.",
  },
  {
    id: "mobile",
    durationSec: 8.2,
    voice: "c_mobile",
    caption: "Built for teams on the move. One shortcut to any action—on desktop or mobile.",
  },
  {
    id: "cta",
    durationSec: 8.8,
    voice: "c_cta",
    caption: "Upgrade from spreadsheets to enterprise control. Book your ABsquareHR demo today.",
  },
];

export function commercialFrames(): number {
  return COMMERCIAL_BEATS.reduce((sum, beat) => sum + Math.round(beat.durationSec * COMMERCIAL_FPS), 0);
}

export const COMMERCIAL_FORMATS: FormatId[] = ["16x9", "4x5", "9x16"];
