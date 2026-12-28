#!/usr/bin/env python3
"""Generate the ABsquareHR launch-ad voiceover with a neural English voice.

Writes WAV files under public/audio/vo. No credentials are read or written.
"""
from __future__ import annotations

import asyncio
import subprocess
import sys
from pathlib import Path

import edge_tts

VOICE = "en-US-AndrewNeural"
RATE = "-4%"
STUDIO = Path(__file__).resolve().parents[1]
OUT = STUDIO / "public" / "audio" / "vo"

LINES = {
    "intro": "Meet ABsquareHR. One workspace for attendance, shifts, and production hours.",
    "hook1": "Night shift ends at 2 a.m. Does attendance still split across two days?",
    "hook2": "Worked hours are not the same as net production hours.",
    "hook3": "Shifts, breaks, and RCM targets should not live in five spreadsheets.",
    "dashboard": "Employees punch in from one duty card for today's shift.",
    "roster": "Overnight assignments stay on a single duty date, even after midnight.",
    "break": "Breaks stay on the live duty, so presence stays accurate.",
    "team": "Punch out at 2:04 a.m. The night shift is still marked present.",
    "org": "Search the live org chart and see reporting lines in one place.",
    "assets": "Issued devices keep their serial numbers attached to the asset.",
    "inbox": "Managers approve a waiting request in one click.",
    "production": "ABsquareHR subtracts breaks, training, and downtime from worked hours to show net production hours.",
    "mobile": "The same duty flow runs on mobile.",
    "cta": "Book a live walkthrough at hrms.joinabsquare.com.",
    "intro_cut": "Meet ABsquareHR.",
    "dashboard_cut": "One duty card for today's shift.",
    "team_cut": "Punch out at 2:04 a.m. Still present.",
    "production_cut": "Net hours after breaks, training, and downtime.",
    "cta_cut": "Book a live walkthrough.",
    "c_intro": "Still running 24/7 shifts and payroll across five spreadsheets? Meet ABsquareHR.",
    "c_command": "One unified workspace for every shift, punch, break, and approval.",
    "c_shifts": "Overnight shifts stay on one workday. Breaks, leaves, and rosters sync automatically.",
    "c_people": "One source of truth from hiring and asset tracking to your live org chart.",
    "c_payroll": "Review every rupee, then lock payroll with Maker-Checker TOTP MFA, with EPF, ESI, PT, Form 24Q, and AES-encrypted payslips built in.",
    "c_mobile": "Built for teams on the move. One shortcut to any action, on desktop or mobile.",
    "c_cta": "Upgrade from spreadsheets to enterprise control. Book your ABsquareHR demo at hrms.joinabsquare.com.",
}


async def save_mp3(text: str, dest: Path) -> None:
    last_error: Exception | None = None
    for attempt in range(6):
        try:
            await edge_tts.Communicate(text, VOICE, rate=RATE).save(str(dest))
            return
        except Exception as error:  # noqa: BLE001 - retry transient TTS disconnects
            last_error = error
            await asyncio.sleep(2 * (attempt + 1))
    raise RuntimeError(f"voice generation failed for {dest.name}: {last_error}")


def to_wav(mp3: Path, wav: Path) -> None:
    result = subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(mp3),
            "-ac",
            "2",
            "-ar",
            "48000",
            str(wav),
        ],
        check=False,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
    )
    if result.returncode != 0:
        sys.stderr.write(result.stderr)
        raise SystemExit(result.returncode)


async def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    tmp = Path("/tmp/absquarehr-ad/vo")
    tmp.mkdir(parents=True, exist_ok=True)
    for key, text in LINES.items():
        mp3 = tmp / f"{key}.mp3"
        wav = OUT / f"{key}.wav"
        await save_mp3(text, mp3)
        to_wav(mp3, wav)
        print("wrote", wav)
        await asyncio.sleep(0.6)


if __name__ == "__main__":
    asyncio.run(main())
