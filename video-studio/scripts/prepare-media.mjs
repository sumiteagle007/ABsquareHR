import { spawnSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";

const clipSrc = process.env.CLIP_DIR ?? "/tmp/absquarehr-ad/clips";
const publicDir = path.resolve("public");
const clipDest = path.join(publicDir, "clips");
const audioDest = path.join(publicDir, "audio");

fs.mkdirSync(clipDest, { recursive: true });
fs.mkdirSync(audioDest, { recursive: true });
const brandDest = path.join(publicDir, "brand");
fs.mkdirSync(brandDest, { recursive: true });
fs.copyFileSync(
  path.resolve("../apps/web/public/brand/absquare-mark.png"),
  path.join(brandDest, "absquare-mark.png"),
);

for (const name of fs.readdirSync(clipSrc)) {
  if (!name.endsWith(".webm")) continue;
  fs.copyFileSync(path.join(clipSrc, name), path.join(clipDest, name));
}

function ffmpeg(args) {
  const result = spawnSync("ffmpeg", ["-y", ...args], { stdio: "inherit" });
  if (result.status !== 0) process.exit(result.status ?? 1);
}

ffmpeg([
  "-f", "lavfi", "-i", "sine=frequency=196:sample_rate=48000:duration=70",
  "-f", "lavfi", "-i", "sine=frequency=247:sample_rate=48000:duration=70",
  "-f", "lavfi", "-i", "sine=frequency=294:sample_rate=48000:duration=70",
  "-filter_complex",
  "[0]volume=0.18[a];[1]volume=0.12[b];[2]volume=0.10[c];[a][b][c]amix=inputs=3:normalize=0,afade=t=in:st=0:d=0.5,afade=t=out:st=68:d=2",
  "-ac", "2",
  path.join(audioDest, "bed.wav"),
]);

if (process.env.SKIP_VOICE === "1") {
  console.log("skipping voice generation");
} else {
  const voice = spawnSync("python3", [path.resolve("scripts/generate-voice.py")], { stdio: "inherit" });
  if (voice.status !== 0) process.exit(voice.status ?? 1);
}

ffmpeg([
  "-f", "lavfi", "-i", "sine=frequency=880:sample_rate=48000:duration=0.08",
  "-af", "afade=t=out:st=0.03:d=0.05,volume=0.4",
  path.join(audioDest, "click.wav"),
]);

ffmpeg([
  "-f", "lavfi", "-i", "sine=frequency=180:sample_rate=48000:duration=4.2",
  "-f", "lavfi", "-i", "sine=frequency=360:sample_rate=48000:duration=4.2",
  "-filter_complex",
  "[0]volume=0.18[a];[1]volume=0.10[b];[a][b]amix=inputs=2:normalize=0,afade=t=in:st=0:d=0.6,afade=t=out:st=3.4:d=0.8",
  "-ac", "2",
  path.join(audioDest, "riser.wav"),
]);

console.log("prepared", clipDest);
