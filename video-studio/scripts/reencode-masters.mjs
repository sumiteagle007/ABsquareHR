/**
 * Re-encodes finished masters to the launch bitrate window and -14 LUFS.
 * Reads and writes only files under AD_OUT. No credentials.
 */
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";

const outDir = process.env.AD_OUT ?? "/opt/cursor/artifacts/absquarehr-ad";
const files = fs.readdirSync(outDir).filter((name) => name.endsWith(".mp4") && !name.startsWith("raw-"));

for (const name of files) {
  const src = path.join(outDir, name);
  const tmp = path.join(outDir, `re-${name}`);
  const result = spawnSync(
    "ffmpeg",
    [
      "-y",
      "-i",
      src,
      "-af",
      "loudnorm=I=-14:TP=-1.5:LRA=11",
      "-c:v",
      "libx264",
      "-profile:v",
      "high",
      "-pix_fmt",
      "yuv420p",
      "-b:v",
      "2400k",
      "-maxrate",
      "3000k",
      "-bufsize",
      "6000k",
      "-c:a",
      "aac",
      "-b:a",
      "192k",
      "-ar",
      "48000",
      "-movflags",
      "+faststart",
      tmp,
    ],
    { stdio: "inherit" },
  );
  if (result.status !== 0) process.exit(result.status ?? 1);
  fs.renameSync(tmp, src);
  console.log("reencoded", src, fs.statSync(src).size);
}
