import React from "react";
import {
  AbsoluteFill,
  Audio,
  Easing,
  Img,
  OffthreadVideo,
  Sequence,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import {
  CTA_LINE,
  CTA_SEC,
  CUTDOWN_BEATS,
  CUTDOWN_CTA_LINE,
  CUTDOWN_CTA_SEC,
  CUTDOWN_INTRO_LINE,
  CUTDOWN_INTRO_SEC,
  FPS,
  HOOK_OPENERS,
  HOOKS,
  INTRO_LINE,
  INTRO_SEC,
  MASTER_BEATS,
  type Beat,
  type FormatId,
  type HookId,
} from "./beats";

const CREAM = "#f6f1e8";
const INK = "#0f172a";
const BLUE = "#1d4ed8";

type Props = {
  hook: HookId;
  format: FormatId;
  cutdown?: boolean;
};

function framesOf(seconds: number): number {
  return Math.round(seconds * FPS);
}

const Caption: React.FC<{ text: string; format: FormatId }> = ({ text, format }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const enter = spring({ frame, fps, config: { damping: 16, stiffness: 120 } });
  const words = text.split(" ");
  const vertical = format !== "16x9";
  const fontSize =
    format === "16x9" ? (text.length > 52 ? 34 : 40) : text.length > 52 ? 30 : 36;
  return (
    <div
      style={{
        position: "absolute",
        left: format === "9x16" ? 48 : 48,
        right: format === "9x16" ? 168 : 48,
        top: format === "9x16" ? 300 : vertical ? 214 : undefined,
        bottom: vertical ? undefined : 22,
        display: "flex",
        justifyContent: "center",
        opacity: enter,
        transform: `translateY(${(1 - enter) * 16}px)`,
        zIndex: 4,
      }}
    >
      <div
        style={{
          background: "rgba(15,23,42,0.92)",
          color: "white",
          fontFamily: "Inter, sans-serif",
          fontWeight: 650,
          fontSize,
          lineHeight: 1.22,
          padding: "14px 24px",
          borderRadius: 18,
          textAlign: "center",
          maxWidth: "100%",
        }}
      >
        {words.map((word, index) => (
          <span key={`${word}-${index}`} style={{ color: index === words.length - 1 ? "#93c5fd" : "white" }}>
            {word}
            {index < words.length - 1 ? " " : ""}
          </span>
        ))}
      </div>
    </div>
  );
};

const SRC_W = 1440;
const SRC_H = 900;

function camera(beat: Beat, viewW: number, minH: number, maxH: number) {
  const scale = viewW / beat.focusW;
  const viewH = Math.min(maxH, Math.max(minH, Math.round(beat.focusH * scale)));
  const visibleSrcH = viewH / scale;
  let srcTop = beat.focusY + beat.focusH / 2 - visibleSrcH / 2;
  srcTop = Math.max(0, Math.min(Math.max(0, SRC_H - visibleSrcH), srcTop));
  const srcLeft = Math.max(0, Math.min(SRC_W - beat.focusW, beat.focusX));
  return {
    viewH,
    dispW: SRC_W * scale,
    dispH: SRC_H * scale,
    left: -srcLeft * scale,
    top: -srcTop * scale,
  };
}

const FocusedVideo: React.FC<{ beat: Beat; viewW: number; minH: number; maxH: number }> = ({
  beat,
  viewW,
  minH,
  maxH,
}) => {
  const shot = camera(beat, viewW, minH, maxH);
  return (
    <div style={{ position: "relative", width: viewW, height: shot.viewH, overflow: "hidden", background: "#fff" }}>
      <OffthreadVideo
        src={staticFile(`clips/${beat.clip}`)}
        startFrom={framesOf(beat.startFromSec)}
        playbackRate={beat.playbackRate ?? 1}
        muted
        style={{
          position: "absolute",
          width: shot.dispW,
          height: shot.dispH,
          left: shot.left,
          top: shot.top,
          maxWidth: "none",
        }}
      />
    </div>
  );
};

const BrowserShot: React.FC<{ beat: Beat; format: FormatId }> = ({ beat, format }) => {
  const framed = format === "16x9";
  const tall = format === "9x16";

  const video = (
    <OffthreadVideo
      src={staticFile(`clips/${beat.clip}`)}
      startFrom={framesOf(beat.startFromSec)}
      playbackRate={beat.playbackRate ?? 1}
      muted
      style={{
        width: "100%",
        height: "100%",
        objectFit: "contain",
        objectPosition: "center center",
      }}
    />
  );

  if (tall) {
    const viewW = 884;
    const shot = camera(beat, viewW, 520, 860);
    return (
      <AbsoluteFill
        style={{
          background: CREAM,
          paddingTop: 400,
          paddingBottom: 430,
          paddingLeft: 28,
          paddingRight: 168,
          justifyContent: "center",
        }}
      >
        <div
          style={{
            width: viewW,
            height: shot.viewH,
            borderRadius: 28,
            overflow: "hidden",
            boxShadow: "0 18px 40px rgba(15,23,42,0.16)",
            background: "#fff",
            position: "relative",
          }}
        >
          <FocusedVideo beat={beat} viewW={viewW} minH={520} maxH={860} />
        </div>
      </AbsoluteFill>
    );
  }

  if (!framed) {
    const viewW = 1024;
    return (
      <AbsoluteFill
        style={{
          background: CREAM,
          paddingTop: 300,
          paddingBottom: 300,
          paddingLeft: 28,
          paddingRight: 28,
          justifyContent: "center",
        }}
      >
        <div
          style={{
            width: "100%",
            borderRadius: 20,
            overflow: "hidden",
            boxShadow: "0 18px 40px rgba(15,23,42,0.14)",
            background: "#fff",
            position: "relative",
          }}
        >
          <div
            style={{
              height: 36,
              background: "#efe8dc",
              display: "flex",
              alignItems: "center",
              gap: 7,
              padding: "0 14px",
            }}
          >
            {["#f87171", "#fbbf24", "#34d399"].map((color) => (
              <span key={color} style={{ width: 9, height: 9, borderRadius: 99, background: color }} />
            ))}
            <span style={{ marginLeft: 8, color: "#64748b", fontFamily: "Inter, sans-serif", fontSize: 14 }}>
              hrms.joinabsquare.com
            </span>
          </div>
          <FocusedVideo beat={beat} viewW={viewW} minH={520} maxH={700} />
        </div>
      </AbsoluteFill>
    );
  }

  return (
    <AbsoluteFill style={{ background: CREAM, padding: "24px 28px 124px" }}>
      <div
        style={{
          width: "100%",
          height: "100%",
          borderRadius: 22,
          overflow: "hidden",
          boxShadow: "0 24px 60px rgba(15,23,42,0.16)",
          background: "#fff",
          position: "relative",
        }}
      >
        <div
          style={{
            height: 42,
            background: "#efe8dc",
            display: "flex",
            alignItems: "center",
            gap: 8,
            padding: "0 16px",
          }}
        >
          {["#f87171", "#fbbf24", "#34d399"].map((color) => (
            <span key={color} style={{ width: 10, height: 10, borderRadius: 99, background: color }} />
          ))}
          <span style={{ marginLeft: 12, color: "#64748b", fontFamily: "Inter, sans-serif", fontSize: 16 }}>
            hrms.joinabsquare.com
          </span>
        </div>
        <div style={{ position: "absolute", inset: "42px 0 0 0", overflow: "hidden", background: "#f8fafc" }}>{video}</div>
      </div>
    </AbsoluteFill>
  );
};

const PhoneShot: React.FC<{ beat: Beat; format: FormatId }> = ({ beat, format }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const rise = spring({ frame, fps, config: { damping: 16, stiffness: 90 } });
  const tall = format === "9x16";
  const wide = format === "16x9";
  return (
    <AbsoluteFill
      style={{
        background: CREAM,
        alignItems: "center",
        justifyContent: "center",
        paddingTop: tall ? 360 : format === "4x5" ? 220 : 24,
        paddingBottom: tall ? 420 : format === "4x5" ? 280 : 110,
        paddingRight: tall ? 120 : 0,
      }}
    >
      <div
        style={{
          width: tall ? 520 : wide ? 360 : 320,
          height: tall ? 1040 : wide ? 720 : 640,
          borderRadius: 48,
          border: "10px solid #0f172a",
          overflow: "hidden",
          background: "#fff",
          transform: `translateY(${(1 - rise) * 30}px)`,
          boxShadow: "0 24px 50px rgba(15,23,42,0.18)",
        }}
      >
        <OffthreadVideo
          src={staticFile(`clips/${beat.clip}`)}
          startFrom={framesOf(beat.startFromSec)}
          playbackRate={beat.playbackRate ?? 1}
          muted
          style={{ width: "100%", height: "100%", objectFit: "cover" }}
        />
      </div>
    </AbsoluteFill>
  );
};

const IntroCard: React.FC<{ format: FormatId; line: string }> = ({ format, line }) => {
  const frame = useCurrentFrame();
  const opacity = interpolate(frame, [0, 10], [0, 1], {
    extrapolateRight: "clamp",
    easing: Easing.out(Easing.cubic),
  });
  const title = format === "16x9" ? 78 : 58;
  return (
    <AbsoluteFill
      style={{
        background: CREAM,
        alignItems: "center",
        justifyContent: "center",
        opacity,
        fontFamily: "Inter, sans-serif",
        paddingLeft: 56,
        paddingRight: format === "9x16" ? 168 : 56,
        paddingTop: format === "9x16" ? 288 : format === "4x5" ? 80 : 0,
        paddingBottom: format === "9x16" ? 422 : format === "4x5" ? 80 : 0,
      }}
    >
      <Img src={staticFile("brand/absquare-mark.png")} style={{ width: format === "16x9" ? 188 : 140, marginBottom: 28 }} />
      <div style={{ color: INK, fontSize: title, fontWeight: 700, letterSpacing: -1 }}>ABsquareHR</div>
      <div
        style={{
          color: INK,
          fontSize: format === "16x9" ? 34 : 28,
          marginTop: 18,
          textAlign: "center",
          maxWidth: 920,
          lineHeight: 1.3,
        }}
      >
        {line}
      </div>
      <div
        style={{
          marginTop: 28,
          background: BLUE,
          color: "white",
          borderRadius: 999,
          padding: "12px 24px",
          fontSize: format === "16x9" ? 24 : 20,
          fontWeight: 650,
        }}
      >
        Workforce operations for real shifts
      </div>
    </AbsoluteFill>
  );
};

const EndCard: React.FC<{ format: FormatId }> = ({ format }) => {
  const frame = useCurrentFrame();
  const opacity = interpolate(frame, [0, 12], [0, 1], {
    extrapolateRight: "clamp",
    easing: Easing.out(Easing.cubic),
  });
  const title = format === "16x9" ? 72 : 56;
  const pillars = ["Multi-tenant workspace", "Desktop and mobile", "Built for real shifts"];
  return (
    <AbsoluteFill
      style={{
        background: CREAM,
        alignItems: "center",
        justifyContent: "center",
        opacity,
        fontFamily: "Inter, sans-serif",
        paddingLeft: 48,
        paddingRight: format === "9x16" ? 168 : 48,
        paddingTop: format === "9x16" ? 288 : format === "4x5" ? 80 : 0,
        paddingBottom: format === "9x16" ? 422 : format === "4x5" ? 80 : 0,
      }}
    >
      <Img src={staticFile("brand/absquare-mark.png")} style={{ width: format === "16x9" ? 168 : 132, marginBottom: 24 }} />
      <div style={{ color: INK, fontSize: title, fontWeight: 700 }}>ABsquareHR</div>
      <div style={{ display: "flex", gap: 12, marginTop: 22, flexWrap: "wrap", justifyContent: "center" }}>
        {pillars.map((pillar) => (
          <div
            key={pillar}
            style={{
              border: "1px solid #d6cbb8",
              borderRadius: 999,
              padding: "8px 14px",
              color: INK,
              fontSize: format === "16x9" ? 22 : 18,
              background: "#fff",
            }}
          >
            {pillar}
          </div>
        ))}
      </div>
      <div style={{ color: INK, fontSize: format === "16x9" ? 40 : 32, marginTop: 28 }}>Book a Live Walkthrough</div>
      <div
        style={{
          marginTop: 18,
          background: BLUE,
          color: "white",
          borderRadius: 999,
          padding: "14px 28px",
          fontSize: format === "16x9" ? 30 : 26,
          fontWeight: 650,
        }}
      >
        hrms.joinabsquare.com
      </div>
    </AbsoluteFill>
  );
};

export const LaunchAd: React.FC<Props> = ({ hook, format, cutdown = false }) => {
  const beats = (cutdown ? CUTDOWN_BEATS : MASTER_BEATS).map((beat) =>
    beat.id === "hook" ? { ...beat, ...HOOK_OPENERS[hook], voice: hook } : beat,
  );
  const introSec = cutdown ? CUTDOWN_INTRO_SEC : INTRO_SEC;
  const introLine = cutdown ? CUTDOWN_INTRO_LINE : INTRO_LINE;
  const introVoice = cutdown ? "intro_cut" : "intro";
  const ctaSec = cutdown ? CUTDOWN_CTA_SEC : CTA_SEC;
  const ctaLine = cutdown ? CUTDOWN_CTA_LINE : CTA_LINE;
  const ctaVoice = cutdown ? "cta_cut" : "cta";
  let cursor = framesOf(introSec);
  return (
    <AbsoluteFill style={{ background: CREAM }}>
      <Audio src={staticFile("audio/bed.wav")} volume={0.08} />
      <Sequence from={0} durationInFrames={framesOf(introSec)}>
        <IntroCard format={format} line={introLine} />
        <Audio src={staticFile(`audio/vo/${introVoice}.wav`)} volume={1} />
      </Sequence>
      {beats.map((beat) => {
        const duration = framesOf(beat.durationSec);
        const from = cursor;
        cursor += duration;
        const caption = beat.id === "hook" ? HOOKS[hook] : beat.caption;
        return (
          <Sequence key={beat.id} from={from} durationInFrames={duration}>
            {beat.mobile ? <PhoneShot beat={beat} format={format} /> : <BrowserShot beat={beat} format={format} />}
            <Caption text={caption} format={format} />
            <Audio src={staticFile(`audio/vo/${beat.voice}.wav`)} volume={1} />
            <Audio src={staticFile("audio/click.wav")} volume={0.16} />
          </Sequence>
        );
      })}
      <Sequence from={cursor} durationInFrames={framesOf(ctaSec)}>
        <EndCard format={format} />
        <Caption text={ctaLine} format={format} />
        <Audio src={staticFile(`audio/vo/${ctaVoice}.wav`)} volume={1} />
      </Sequence>
    </AbsoluteFill>
  );
};
