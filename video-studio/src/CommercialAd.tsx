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
import type { FormatId } from "./beats";
import { COMMERCIAL_BEATS, COMMERCIAL_FPS } from "./commercial";

const CREAM = "#f6f1e8";
const INK = "#0f172a";
const BLUE = "#1d4ed8";
const NAVY = "#07111f";
const SRC_W = 1440;
const SRC_H = 900;
const SIDEBAR_W = 268;
const CameraContext = React.createContext<{ format: FormatId; viewW: number; viewH: number }>({
  format: "16x9",
  viewW: SRC_W,
  viewH: SRC_H,
});

function focusCamera(viewW: number, viewH: number, zoom: number, originX: number, originY: number) {
  const focusW = SRC_W - SIDEBAR_W;
  const scale = (viewW / focusW) * zoom;
  const dispW = SRC_W * scale;
  const dispH = SRC_H * scale;
  let left = viewW / 2 - (originX / 100) * dispW;
  let top = viewH / 2 - (originY / 100) * dispH;
  left = Math.min(0, Math.max(viewW - dispW, left));
  top = Math.min(0, Math.max(viewH - dispH, top));
  if (dispW - SIDEBAR_W * scale >= viewW) {
    left = Math.min(left, -SIDEBAR_W * scale);
  }
  return { left, top, dispW, dispH };
}

type Props = { format: FormatId };

function framesOf(seconds: number): number {
  return Math.round(seconds * COMMERCIAL_FPS);
}

const Badge: React.FC<{ text: string; delay?: number; tone?: "blue" | "light" }> = ({
  text,
  delay = 8,
  tone = "blue",
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const enter = spring({ frame: Math.max(0, frame - delay), fps, config: { damping: 14, stiffness: 140 } });
  return (
    <div
      style={{
        opacity: enter,
        transform: `translateY(${(1 - enter) * 18}px) scale(${0.92 + enter * 0.08})`,
        background: tone === "blue" ? BLUE : "rgba(255,255,255,0.94)",
        color: tone === "blue" ? "white" : INK,
        borderRadius: 999,
        padding: "10px 18px",
        fontFamily: "Inter, sans-serif",
        fontWeight: 700,
        fontSize: 22,
        boxShadow: "0 12px 28px rgba(15,23,42,0.18)",
        whiteSpace: "nowrap",
      }}
    >
      {text}
    </div>
  );
};

const Caption: React.FC<{ text: string; format: FormatId }> = ({ text, format }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const enter = spring({ frame, fps, config: { damping: 16, stiffness: 120 } });
  return (
    <div
      style={{
        position: "absolute",
        left: 40,
        right: format === "9x16" ? 120 : 40,
        bottom: format === "9x16" ? 200 : 22,
        display: "flex",
        justifyContent: "center",
        opacity: enter,
        transform: `translateY(${(1 - enter) * 14}px)`,
        zIndex: 6,
      }}
    >
      <div
        style={{
          background: "rgba(15,23,42,0.92)",
          color: "white",
          fontFamily: "Inter, sans-serif",
          fontWeight: 700,
          fontSize: format === "16x9" ? 30 : format === "4x5" ? 26 : 24,
          lineHeight: 1.25,
          padding: "12px 20px",
          borderRadius: 18,
          textAlign: "center",
          maxWidth: "100%",
        }}
      >
        {text}
      </div>
    </div>
  );
};

const ZoomClip: React.FC<{
  clip: string;
  startFromSec?: number;
  playbackRate?: number;
  zoomFrom?: number;
  zoomTo?: number;
  originX?: number;
  originY?: number;
}> = ({
  clip,
  startFromSec = 0.4,
  playbackRate = 1,
  zoomFrom = 1.04,
  zoomTo = 1.28,
  originX = 50,
  originY = 42,
}) => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();
  const camera = React.useContext(CameraContext);
  const zoom = interpolate(frame, [0, durationInFrames], [zoomFrom, zoomTo], {
    extrapolateRight: "clamp",
    easing: Easing.inOut(Easing.cubic),
  });
  const framedZoom = camera.format === "16x9" ? 1 + (zoom - 1) * 0.45 : 1 + (zoom - 1) * 0.18;
  if (camera.format !== "16x9") {
    const placed = focusCamera(camera.viewW, camera.viewH, framedZoom, originX, originY);
    return (
      <AbsoluteFill style={{ overflow: "hidden", background: "#fff" }}>
        <OffthreadVideo
          src={staticFile(`clips/${clip}`)}
          startFrom={framesOf(startFromSec)}
          playbackRate={playbackRate}
          muted
          style={{
            position: "absolute",
            width: placed.dispW,
            height: placed.dispH,
            left: placed.left,
            top: placed.top,
            maxWidth: "none",
          }}
        />
      </AbsoluteFill>
    );
  }
  return (
    <AbsoluteFill style={{ overflow: "hidden", background: "#fff" }}>
      <OffthreadVideo
        src={staticFile(`clips/${clip}`)}
        startFrom={framesOf(startFromSec)}
        playbackRate={playbackRate}
        muted
        style={{
          width: "100%",
          height: "100%",
          objectFit: "contain",
          transform: `scale(${framedZoom})`,
          transformOrigin: `${originX}% ${Math.max(originY, 46)}%`,
        }}
      />
    </AbsoluteFill>
  );
};

const BrowserFrame: React.FC<{ children: React.ReactNode; format: FormatId; tilt?: boolean }> = ({
  children,
  format,
  tilt = false,
}) => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const enter = spring({ frame, fps, config: { damping: 16, stiffness: 90 } });
  const rotate = tilt ? interpolate(enter, [0, 1], [8, 0]) : 0;
  const padTop = format === "16x9" ? 74 : format === "4x5" ? 236 : 300;
  const padBottom = format === "16x9" ? 100 : format === "4x5" ? 188 : 300;
  const chrome = 40;
  const maxW = width - (format === "16x9" ? 48 : 36);
  const maxH = height - padTop - padBottom - chrome;
  const sourceAspect = format === "16x9" ? SRC_W / SRC_H : (SRC_W - SIDEBAR_W) / SRC_H;
  let contentW = maxW;
  let contentH = contentW / sourceAspect;
  if (contentH > maxH) {
    contentH = maxH;
    contentW = contentH * sourceAspect;
  }
  return (
    <AbsoluteFill
      style={{
        background: CREAM,
        alignItems: "center",
        paddingTop: padTop,
      }}
    >
      <div
        style={{
          position: "relative",
          width: contentW,
          height: contentH + chrome,
          borderRadius: 22,
          overflow: "hidden",
          boxShadow: "0 24px 60px rgba(15,23,42,0.18)",
          background: "#fff",
          transform: `perspective(1400px) rotateX(${rotate}deg) translateY(${(1 - enter) * 28}px)`,
        }}
      >
        <div
          style={{
            height: 40,
            background: "#efe8dc",
            display: "flex",
            alignItems: "center",
            gap: 8,
            padding: "0 16px",
            position: "relative",
            zIndex: 2,
          }}
        >
          {["#f87171", "#fbbf24", "#34d399"].map((color) => (
            <span key={color} style={{ width: 10, height: 10, borderRadius: 99, background: color }} />
          ))}
          <span style={{ marginLeft: 10, color: "#64748b", fontFamily: "Inter, sans-serif", fontSize: 15 }}>
            hrms.joinabsquare.com
          </span>
        </div>
        <div style={{ position: "absolute", inset: "40px 0 0 0", overflow: "hidden" }}>
          <CameraContext.Provider value={{ format, viewW: contentW, viewH: contentH }}>{children}</CameraContext.Provider>
        </div>
      </div>
    </AbsoluteFill>
  );
};

const IntroMontage: React.FC<{ format: FormatId }> = ({ format }) => {
  const frame = useCurrentFrame();
  const shatter = interpolate(frame, [108, 126], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const logo = spring({ frame: Math.max(0, frame - 126), fps: 30, config: { damping: 14, stiffness: 110 } });
  const hook = interpolate(frame, [0, 10], [0, 1], { extrapolateRight: "clamp" });
  const sheets = [
    { title: "Night roster.xlsx", rows: ["Night 17:00–02:00", "Crosses midnight", "EMP-0006"], x: 6, y: 26, rot: -8 },
    { title: "Payroll lock.csv", rows: ["Gross ₹10.8L", "Maker pending", "NEFT hold"], x: 62, y: 22, rot: 7 },
    { title: "Missed punch 02:04", rows: ["Punch out 02:04", "Split across days", "Status unknown"], x: 8, y: 58, rot: 4 },
    { title: "Breaks tracker.xlsx", rows: ["Start 14:02", "End missing", "Duty mismatch"], x: 64, y: 56, rot: -6 },
    { title: "Leave ledger.xlsx", rows: ["CL pending", "EL unused", "Sandwich rule?"], x: 36, y: 40, rot: 2 },
  ];
  return (
    <AbsoluteFill style={{ background: NAVY, fontFamily: "Inter, sans-serif", overflow: "hidden" }}>
      <div
        style={{
          position: "absolute",
          top: format === "16x9" ? 56 : 120,
          left: 48,
          right: 48,
          textAlign: "center",
          color: "white",
          fontSize: format === "16x9" ? 42 : 32,
          fontWeight: 750,
          lineHeight: 1.2,
          opacity: hook * (1 - shatter),
          transform: `translateY(${(1 - hook) * 16}px)`,
        }}
      >
        Still running 24/7 shifts and payroll across five spreadsheets?
      </div>
      {sheets.map((sheet, index) => {
        const drift = interpolate(frame, [0, 108], [0, 1], { extrapolateRight: "clamp" });
        const explode = shatter;
        return (
          <div
            key={sheet.title}
            style={{
              position: "absolute",
              left: `${sheet.x + explode * (index % 2 === 0 ? -22 : 22)}%`,
              top: `${sheet.y + explode * (index < 2 ? -18 : 18)}%`,
              width: format === "16x9" ? 340 : format === "9x16" ? 300 : 280,
              padding: 18,
              borderRadius: 16,
              background: "rgba(255,255,255,0.1)",
              border: "1px solid rgba(255,255,255,0.18)",
              color: "white",
              opacity: 1 - explode,
              transform: `rotate(${sheet.rot + drift * 4}deg) scale(${1 + explode * 0.22})`,
            }}
          >
            <div style={{ fontSize: 13, opacity: 0.7, marginBottom: 8 }}>Spreadsheet</div>
            <div style={{ fontSize: 26, fontWeight: 700, marginBottom: 12 }}>{sheet.title}</div>
            {sheet.rows.map((row) => (
              <div key={row} style={{ fontSize: 16, opacity: 0.82, padding: "4px 0", borderTop: "1px solid rgba(255,255,255,0.12)" }}>
                {row}
              </div>
            ))}
          </div>
        );
      })}
      <AbsoluteFill style={{ alignItems: "center", justifyContent: "center", opacity: logo }}>
        <div
          style={{
            position: "absolute",
            width: format === "16x9" ? 420 : 320,
            height: format === "16x9" ? 420 : 320,
            borderRadius: 999,
            background: "radial-gradient(circle, rgba(96,165,250,0.38) 0%, rgba(7,17,31,0) 70%)",
          }}
        />
        <Img src={staticFile("brand/absquare-mark.png")} style={{ width: format === "16x9" ? 168 : 128, marginBottom: 22 }} />
        <div style={{ color: "white", fontSize: format === "16x9" ? 72 : 52, fontWeight: 750 }}>ABsquareHR</div>
        <div style={{ color: "#bfdbfe", fontSize: format === "16x9" ? 30 : 24, marginTop: 14, textAlign: "center", padding: "0 48px" }}>
          Meet ABsquareHR.
        </div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

const PayrollBeat: React.FC<{ format: FormatId }> = ({ format }) => {
  const pills = ["Multi-Tenant RLS", "Live TOTP MFA", "AES-Encrypted Payslips", "Zero-Trust Support"];
  return (
    <AbsoluteFill>
      <Sequence durationInFrames={framesOf(6.4)}>
        <BrowserFrame format={format}>
          <ZoomClip clip="11-payroll-lock.webm" startFromSec={5.4} zoomFrom={1.02} zoomTo={1.1} originX={50} originY={68} />
        </BrowserFrame>
      </Sequence>
      <Sequence from={framesOf(6.4)} durationInFrames={framesOf(5.2)}>
        <BrowserFrame format={format}>
          <ZoomClip clip="11-payroll-lock.webm" startFromSec={13.2} zoomFrom={1.02} zoomTo={1.08} originX={50} originY={70} />
        </BrowserFrame>
      </Sequence>
      <div
        style={{
          position: "absolute",
          top: format === "16x9" ? 14 : format === "4x5" ? 96 : 168,
          left: 48,
          right: 48,
          display: "flex",
          gap: 10,
          flexWrap: "wrap",
          justifyContent: "center",
          zIndex: 5,
        }}
      >
        {pills.map((pill, index) => (
          <Badge key={pill} text={pill} delay={10 + index * 8} />
        ))}
      </div>
      <Caption text="Lock payroll with Maker-Checker TOTP MFA, EPF, ESI, PT, and Form 24Q." format={format} />
    </AbsoluteFill>
  );
};

const MobileBeat: React.FC<{ format: FormatId }> = ({ format }) => {
  const frame = useCurrentFrame();
  const rise = spring({ frame, fps: 30, config: { damping: 15, stiffness: 90 } });
  const stacked = format !== "16x9";
  return (
    <AbsoluteFill style={{ background: CREAM, fontFamily: "Inter, sans-serif" }}>
      <div
        style={{
          position: "absolute",
          inset: stacked ? (format === "9x16" ? "150px 28px 340px" : "160px 28px 280px") : "48px 48px 130px",
          display: "flex",
          flexDirection: stacked ? "column" : "row",
          gap: 24,
          alignItems: "center",
          justifyContent: "center",
        }}
      >
        <div
          style={{
            width: stacked ? 300 : 320,
            height: stacked ? (format === "9x16" ? 600 : 500) : 640,
            borderRadius: 42,
            border: "10px solid #0f172a",
            overflow: "hidden",
            background: "#fff",
            transform: `translateY(${(1 - rise) * 40}px)`,
            boxShadow: "0 24px 50px rgba(15,23,42,0.18)",
          }}
        >
          <OffthreadVideo
            src={staticFile("clips/10-mobile.webm")}
            startFrom={framesOf(3.6)}
            muted
            style={{ width: "100%", height: "100%", objectFit: "cover", objectPosition: "50% 0%" }}
          />
        </div>
        <div
          style={{
            flex: 1,
            width: "100%",
            height: stacked ? (format === "9x16" ? 500 : 340) : "100%",
            borderRadius: 22,
            overflow: "hidden",
            boxShadow: "0 24px 50px rgba(15,23,42,0.16)",
            background: "#fff",
            position: "relative",
          }}
        >
          {stacked ? (
            <OffthreadVideo
              src={staticFile("clips/12-cmdk.webm")}
              startFrom={framesOf(5.2)}
              playbackRate={0.5}
              muted
              style={{ width: "100%", height: "100%", objectFit: "cover", objectPosition: "50% 22%" }}
            />
          ) : (
            <ZoomClip clip="12-cmdk.webm" startFromSec={5.2} playbackRate={0.5} zoomFrom={1.02} zoomTo={1.08} originX={50} originY={28} />
          )}
        </div>
      </div>
      <div style={{ position: "absolute", top: stacked ? 88 : 8, left: 24, display: "flex", justifyContent: "flex-start" }}>
        <Badge text="Ctrl K · Desktop and mobile" />
      </div>
      <Caption text="Built for teams on the move. One shortcut to any action—on desktop or mobile." format={format} />
    </AbsoluteFill>
  );
};

const EndCard: React.FC<{ format: FormatId }> = ({ format }) => {
  const frame = useCurrentFrame();
  const opacity = interpolate(frame, [0, 12], [0, 1], { extrapolateRight: "clamp" });
  const badges = ["India Statutory Ready", "Enterprise Security", "24/7 Shift Engine"];
  return (
    <AbsoluteFill
      style={{
        background: "linear-gradient(160deg, #07111f 0%, #1e1b4b 58%, #312e81 100%)",
        alignItems: "center",
        justifyContent: "center",
        opacity,
        fontFamily: "Inter, sans-serif",
        padding: 48,
      }}
    >
      <div
        style={{
          position: "absolute",
          width: format === "16x9" ? 460 : 340,
          height: format === "16x9" ? 460 : 340,
          borderRadius: 999,
          background: "radial-gradient(circle, rgba(129,140,248,0.34) 0%, rgba(7,17,31,0) 72%)",
        }}
      />
      <Img src={staticFile("brand/absquare-mark.png")} style={{ width: format === "16x9" ? 156 : 120, marginBottom: 20 }} />
      <div style={{ color: "white", fontSize: format === "16x9" ? 68 : 48, fontWeight: 750 }}>ABsquareHR</div>
      <div style={{ display: "flex", gap: 12, marginTop: 26, flexWrap: "wrap", justifyContent: "center" }}>
        {badges.map((badge, index) => (
          <Badge key={badge} text={badge} delay={8 + index * 6} tone="light" />
        ))}
      </div>
      <div
        style={{
          marginTop: 34,
          background: BLUE,
          color: "white",
          borderRadius: 999,
          padding: "16px 32px",
          fontSize: format === "16x9" ? 32 : 26,
          fontWeight: 750,
        }}
      >
        Book a Live Demo
      </div>
      <div style={{ color: "#dbeafe", fontSize: 24, marginTop: 16 }}>hrms.joinabsquare.com</div>
    </AbsoluteFill>
  );
};

export const CommercialAd: React.FC<Props> = ({ format }) => {
  let cursor = 0;
  const sequences = COMMERCIAL_BEATS.map((beat) => {
    const from = cursor;
    const duration = framesOf(beat.durationSec);
    cursor += duration;
    return { beat, from, duration };
  });

  return (
    <AbsoluteFill style={{ background: CREAM }}>
      <Audio src={staticFile("audio/bed.wav")} volume={0.07} />
      <Audio src={staticFile("audio/riser.wav")} volume={0.28} />
      {sequences.map(({ beat, from, duration }) => (
        <Sequence key={beat.id} from={from} durationInFrames={duration}>
          {beat.id === "intro" ? <IntroMontage format={format} /> : null}
          {beat.id === "command" ? (
            <AbsoluteFill>
              <BrowserFrame format={format} tilt>
                <ZoomClip clip="02-dashboard-punch.webm" startFromSec={4.0} zoomFrom={1.02} zoomTo={1.08} originX={50} originY={40} />
              </BrowserFrame>
              <div style={{ position: "absolute", top: format === "16x9" ? 14 : 112, right: 56, zIndex: 5 }}>
                <Badge text="Live Duty Window" />
              </div>
              <Caption text={beat.caption} format={format} />
            </AbsoluteFill>
          ) : null}
          {beat.id === "shifts" ? (
            <AbsoluteFill>
              <Sequence durationInFrames={framesOf(3.8)}>
                <BrowserFrame format={format}>
                  <ZoomClip clip="01-night-shift.webm" startFromSec={5.0} zoomFrom={1.02} zoomTo={1.08} originX={50} originY={56} />
                </BrowserFrame>
                <div style={{ position: "absolute", top: format === "16x9" ? 14 : 112, right: 56, zIndex: 5 }}>
                  <Badge text="Night 17:00–02:00 · Crosses midnight" />
                </div>
              </Sequence>
              <Sequence from={framesOf(3.8)} durationInFrames={framesOf(2.7)}>
                <BrowserFrame format={format}>
                  <ZoomClip clip="04-break.webm" startFromSec={6.0} zoomFrom={1.02} zoomTo={1.08} originX={50} originY={40} />
                </BrowserFrame>
                <div style={{ position: "absolute", top: format === "16x9" ? 14 : 112, right: 56, zIndex: 5 }}>
                  <Badge text="Breaks stay on the live duty" />
                </div>
              </Sequence>
              <Sequence from={framesOf(6.5)} durationInFrames={framesOf(2.7)}>
                <BrowserFrame format={format}>
                  <ZoomClip clip="13-leave.webm" startFromSec={5.0} zoomFrom={1.02} zoomTo={1.08} originX={50} originY={36} />
                </BrowserFrame>
                <div style={{ position: "absolute", top: format === "16x9" ? 14 : 112, right: 56, zIndex: 5 }}>
                  <Badge text="Leave ledger in the same workspace" />
                </div>
              </Sequence>
              <Caption text={beat.caption} format={format} />
            </AbsoluteFill>
          ) : null}
          {beat.id === "people" ? (
            <AbsoluteFill>
              <Sequence durationInFrames={framesOf(4.2)}>
                <BrowserFrame format={format}>
                  <ZoomClip clip="06-org-chart.webm" startFromSec={6.0} zoomFrom={1.02} zoomTo={1.08} originX={50} originY={46} />
                </BrowserFrame>
                <div style={{ position: "absolute", top: format === "16x9" ? 14 : 112, right: 56, zIndex: 5 }}>
                  <Badge text="Vikram Mehta → teams" />
                </div>
              </Sequence>
              <Sequence from={framesOf(4.2)} durationInFrames={framesOf(4.0)}>
                <BrowserFrame format={format}>
                  <ZoomClip clip="07-assets.webm" startFromSec={6.0} zoomFrom={1.02} zoomTo={1.08} originX={50} originY={44} />
                </BrowserFrame>
                <div style={{ position: "absolute", top: format === "16x9" ? 14 : 112, right: 56, zIndex: 5 }}>
                  <Badge text="Role-scoped hierarchy and asset custody" />
                </div>
              </Sequence>
              <Caption text={beat.caption} format={format} />
            </AbsoluteFill>
          ) : null}
          {beat.id === "payroll" ? <PayrollBeat format={format} /> : null}
          {beat.id === "mobile" ? <MobileBeat format={format} /> : null}
          {beat.id === "cta" ? <EndCard format={format} /> : null}
          <Audio src={staticFile(`audio/vo/${beat.voice}.wav`)} volume={1} />
          {beat.id !== "intro" && beat.id !== "cta" ? <Audio src={staticFile("audio/click.wav")} volume={0.14} /> : null}
        </Sequence>
      ))}
    </AbsoluteFill>
  );
};
