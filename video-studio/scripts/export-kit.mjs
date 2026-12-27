/**
 * Writes closed captions and high-CTR thumbnails for the launch-ad exports.
 * Captions follow the approved beat timings. Thumbnails use a live product still
 * plus a four-word headline. No credentials are read or written.
 */
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const studio = path.resolve(here, "..");
const outDir = process.env.AD_OUT ?? "/opt/cursor/artifacts/absquarehr-ad";
const stillDir = process.env.STILL_DIR ?? "/tmp/absquarehr-ad/stills";

const HOOKS = {
  hook1: "Night shift ends at 2am. Does attendance still split across two days?",
  hook2: "Worked hours are not the same as net production hours.",
  hook3: "Shifts, breaks, and RCM targets should not live in five spreadsheets.",
};

const MASTER = [
  { id: "hook", start: 0, end: 3, caption: null },
  { id: "dashboard", start: 3, end: 8, caption: "One place for today’s duty" },
  { id: "roster", start: 8, end: 13, caption: "Overnight stays on one date" },
  { id: "break", start: 13, end: 18, caption: "Breaks and presence, live" },
  { id: "team", start: 18, end: 23, caption: "Night out at 02:04. Still present." },
  { id: "org", start: 23, end: 27, caption: "Search the live org chart" },
  { id: "assets", start: 27, end: 30.5, caption: "Serial numbers stay with the asset" },
  { id: "inbox", start: 30.5, end: 34.5, caption: "Approve the request in one click" },
  { id: "production", start: 34.5, end: 41.5, caption: "Net hours. Real efficiency." },
  { id: "mobile", start: 41.5, end: 47, caption: "Same duty flow on mobile" },
  { id: "cta", start: 47, end: 52, caption: "Book a Live Walkthrough. hrms.joinabsquare.com" },
];

const CUTDOWN = [
  { id: "hook", start: 0, end: 3, caption: null },
  { id: "dashboard", start: 3, end: 6.2, caption: "One place for today’s duty" },
  { id: "team", start: 6.2, end: 9.8, caption: "Night out at 02:04. Still present." },
  { id: "production", start: 9.8, end: 14, caption: "Net hours. Real efficiency." },
  { id: "cta", start: 14, end: 18, caption: "Book a Live Walkthrough. hrms.joinabsquare.com" },
];

const EXPORTS = [
  ...["hook1", "hook2", "hook3"].flatMap((hook) =>
    ["16x9", "4x5", "9x16"].map((format) => ({
      file: `absquarehr-${hook}-${format}`,
      hook,
      beats: MASTER,
    })),
  ),
  { file: "absquarehr-cutdown-16x9", hook: "hook1", beats: CUTDOWN },
  { file: "absquarehr-cutdown-4x5", hook: "hook1", beats: CUTDOWN },
];

const CLIP_DIR = process.env.CLIP_DIR ?? "/tmp/absquarehr-ad/clips";

const THUMBS = [
  {
    id: "hook1",
    headline: "Night shift. One date.",
    clip: "01-night-shift.webm",
    at: 4.2,
  },
  {
    id: "hook2",
    headline: "Net hours. Real efficiency.",
    clip: "09-production.webm",
    at: 5.0,
  },
  {
    id: "hook3",
    headline: "One system. Real shifts.",
    clip: "05-team-attendance.webm",
    at: 7.2,
  },
  {
    id: "cutdown",
    headline: "Night out. Still present.",
    clip: "05-team-attendance.webm",
    at: 7.2,
  },
];

function pad(n, width = 2) {
  return String(n).padStart(width, "0");
}

function stamp(seconds, sep) {
  const ms = Math.round(seconds * 1000);
  const h = Math.floor(ms / 3600000);
  const m = Math.floor((ms % 3600000) / 60000);
  const s = Math.floor((ms % 60000) / 1000);
  const milli = ms % 1000;
  return `${pad(h)}:${pad(m)}:${pad(s)}${sep}${pad(milli, 3)}`;
}

function captionFor(beat, hook) {
  return beat.caption ?? HOOKS[hook];
}

function writeCaptions(job) {
  const srt = [];
  const vtt = ["WEBVTT", ""];
  job.beats.forEach((beat, index) => {
    const text = captionFor(beat, job.hook);
    srt.push(String(index + 1));
    srt.push(`${stamp(beat.start, ",")} --> ${stamp(beat.end, ",")}`);
    srt.push(text);
    srt.push("");
    vtt.push(`${stamp(beat.start, ".")} --> ${stamp(beat.end, ".")}`);
    vtt.push(text);
    vtt.push("");
  });
  fs.writeFileSync(path.join(outDir, `${job.file}.srt`), srt.join("\n"));
  fs.writeFileSync(path.join(outDir, `${job.file}.vtt`), vtt.join("\n"));
}

function ffmpeg(args) {
  const result = spawnSync("ffmpeg", ["-y", ...args], { stdio: "inherit" });
  if (result.status !== 0) process.exit(result.status ?? 1);
}

function fontFile() {
  const candidates = [
    "/usr/share/fonts/truetype/macos/Inter-Bold.ttf",
    "/usr/share/fonts/truetype/macos/Inter-SemiBold.ttf",
    "/usr/share/fonts/opentype/inter/Inter-Bold.otf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
  ];
  return candidates.find((file) => fs.existsSync(file));
}

function writeThumb(thumb, width, height) {
  const clip = path.join(CLIP_DIR, thumb.clip);
  if (!fs.existsSync(clip)) {
    console.error("missing clip", clip);
    process.exit(1);
  }
  const font = fontFile();
  if (!font) {
    console.error("no bold font found for thumbnails");
    process.exit(1);
  }
  const dest = path.join(outDir, `absquarehr-${thumb.id}-${width}x${height}.png`);
  const still = path.join("/tmp/absquarehr-ad", `thumb-src-${thumb.id}.png`);
  ffmpeg(["-ss", String(thumb.at), "-i", clip, "-frames:v", "1", "-update", "1", still]);

  const landscape = width > height;
  const headlineSize = landscape ? 72 : 54;
  const productW = landscape ? 1680 : 1040;
  const productY = landscape ? 150 : 250;
  ffmpeg([
    "-f",
    "lavfi",
    "-i",
    `color=c=0xf6f1e8:s=${width}x${height}:d=1`,
    "-i",
    still,
    "-filter_complex",
    [
      `[1:v]scale=${productW}:-1[shot]`,
      `[0:v][shot]overlay=(W-w)/2:${productY}[base]`,
      `[base]drawtext=fontfile=${font}:text='${thumb.headline.replace(/'/g, "\\'")}':fontcolor=0x0f172a:fontsize=${headlineSize}:x=(w-text_w)/2:y=${landscape ? 48 : 120}[out]`,
    ].join(";"),
    "-map",
    "[out]",
    "-frames:v",
    "1",
    "-update",
    "1",
    dest,
  ]);
  console.log("wrote", dest);
}

fs.mkdirSync(outDir, { recursive: true });

for (const job of EXPORTS) {
  writeCaptions(job);
  console.log("captions", job.file);
}

for (const thumb of THUMBS) {
  writeThumb(thumb, 1920, 1080);
  writeThumb(thumb, 1080, 1350);
}

const kitSrc = path.resolve(studio, "..", "MARKETING_KIT.md");
if (fs.existsSync(kitSrc)) {
  fs.copyFileSync(kitSrc, path.join(outDir, "MARKETING_KIT.md"));
}

console.log("export kit ready", outDir);
