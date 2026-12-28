# ABsquareHR launch-ad studio

Live UAT capture and Remotion masters for the ABsquareHR launch suite.

## Capture

```bash
DEMO_URL=https://hrms.joinabsquare.com DEMO_PASSWORD=... node scripts/capture-demo.mjs
DEMO_URL=https://hrms.joinabsquare.com DEMO_PASSWORD=... node scripts/capture-commercial.mjs
```

`DEMO_PASSWORD` is read from the environment. It is never written into clip metadata.

## Render

```bash
python3 -m pip install --user edge-tts
node scripts/render-ads.mjs
node scripts/render-commercial.mjs
node scripts/export-kit.mjs
```

`render-ads.mjs` generates the neural voiceover before Remotion starts.

Launch-ad outputs land in `/opt/cursor/artifacts/absquarehr-ad`. Commercial masters land in `/opt/cursor/artifacts/absquarehr-commercial`. Do not commit MP4, WebM, or WAV files.
