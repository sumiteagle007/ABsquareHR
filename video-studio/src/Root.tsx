import React from "react";
import { Composition } from "remotion";
import { CommercialAd } from "./CommercialAd";
import { LaunchAd } from "./LaunchAd";
import {
  CTA_SEC,
  CUTDOWN_BEATS,
  CUTDOWN_CTA_SEC,
  CUTDOWN_INTRO_SEC,
  INTRO_SEC,
  MASTER_BEATS,
  beatFrames,
  type FormatId,
  type HookId,
} from "./beats";
import { commercialFrames } from "./commercial";

const SIZES: Record<FormatId, { width: number; height: number }> = {
  "16x9": { width: 1920, height: 1080 },
  "4x5": { width: 1080, height: 1350 },
  "9x16": { width: 1080, height: 1920 },
};

const HOOKS: HookId[] = ["hook1", "hook2", "hook3"];
const FORMATS: FormatId[] = ["16x9", "4x5", "9x16"];

export const RemotionRoot: React.FC = () => {
  return (
    <>
      {HOOKS.flatMap((hook) =>
        FORMATS.map((format) => (
          <Composition
            key={`${hook}-${format}`}
            id={`${hook}-${format}`}
            component={LaunchAd}
            durationInFrames={beatFrames(MASTER_BEATS, CTA_SEC, INTRO_SEC)}
            fps={30}
            width={SIZES[format].width}
            height={SIZES[format].height}
            defaultProps={{ hook, format, cutdown: false }}
          />
        )),
      )}
      {(["16x9", "4x5"] as FormatId[]).map((format) => (
        <Composition
          key={`cut-${format}`}
          id={`cutdown-${format}`}
          component={LaunchAd}
          durationInFrames={beatFrames(CUTDOWN_BEATS, CUTDOWN_CTA_SEC, CUTDOWN_INTRO_SEC)}
          fps={30}
          width={SIZES[format].width}
          height={SIZES[format].height}
          defaultProps={{ hook: "hook1", format, cutdown: true }}
        />
      ))}
      {FORMATS.map((format) => (
        <Composition
          key={`commercial-${format}`}
          id={`commercial-${format}`}
          component={CommercialAd}
          durationInFrames={commercialFrames()}
          fps={30}
          width={SIZES[format].width}
          height={SIZES[format].height}
          defaultProps={{ format }}
        />
      ))}
    </>
  );
};
