# ABsquareHR launch-ad studio

Live UAT capture and Remotion masters for the ABsquareHR launch suite.

## Capture

```bash
DEMO_URL=https://hrms.joinabsquare.com DEMO_PASSWORD=... node scripts/capture-demo.mjs
```

`DEMO_PASSWORD` is read from the environment. It is never written into clip metadata.

## Render

```bash
node scripts/render-ads.mjs
node scripts/export-kit.mjs
```

Outputs land in `/opt/cursor/artifacts/absquarehr-ad`. Do not commit MP4, WebM, or WAV files.
