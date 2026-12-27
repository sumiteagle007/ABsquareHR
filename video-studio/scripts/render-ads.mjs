import { spawnSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";

const outDir = process.env.AD_OUT ?? "/opt/cursor/artifacts/absquarehr-ad";
fs.mkdirSync(outDir, { recursive: true });

const jobs = [
  ...["hook1", "hook2", "hook3"].flatMap((hook) =>
    ["16x9", "4x5", "9x16"].map((format) => ({
      id: `${hook}-${format}`,
      file: `absquarehr-${hook}-${format}.mp4`,
    })),
  ),
  { id: "cutdown-16x9", file: "absquarehr-cutdown-16x9.mp4" },
  { id: "cutdown-4x5", file: "absquarehr-cutdown-4x5.mp4" },
];

function run(cmd, args) {
  const result = spawnSync(cmd, args, { stdio: "inherit" });
  if (result.status !== 0) process.exit(result.status ?? 1);
}

run("node", ["scripts/prepare-media.mjs"]);

for (const job of jobs) {
  const raw = path.join(outDir, `raw-${job.file}`);
  const dest = path.join(outDir, job.file);
  run("npx", ["remotion", "render", "src/index.ts", job.id, raw, "--log=error"]);
  run("ffmpeg", [
    "-y", "-i", raw,
    "-af", "loudnorm=I=-14:TP=-1.5:LRA=11,alimiter=limit=0.841:level=false",
    "-c:v", "libx264", "-profile:v", "high", "-pix_fmt", "yuv420p",
    "-b:v", "2200k", "-minrate", "2200k", "-maxrate", "2200k", "-bufsize", "4400k",
    "-x264-params", "nal-hrd=cbr:force-cfr=1",
    "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
    "-movflags", "+faststart",
    dest,
  ]);
  fs.rmSync(raw, { force: true });
  console.log("wrote", dest);
}
