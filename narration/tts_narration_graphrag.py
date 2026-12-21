"""Japanese narration for the GraphRAG tutorial demo videos (cloud TTS).
Adapted from Dejima-web scripts/demo/tts_narration.py: same services, same key files, same audio chain.

The exported video is never modified. Each scene is lengthened (its last frame held) when the narration needs
more time, so the speech is never sped up.

    python tts_narration_graphrag.py --video demo1.mp4 --scenes demo1_bridge.json
    (add --sample to synthesize the first scene only; --out FILE to choose the output name)

Default service: edge (pip install edge-tts; voice ja-JP-NanamiNeural; no API key; as in Ultraverse-demo).
TTS_RATE (e.g. "+10%") changes the speaking rate. Other services (--service azure|openai|elevenlabs) need
API keys: environment, or %LOCALAPPDATA%\\dejima\\tts\\{azure,openai,elevenlabs}.key  (as in Dejima-web).
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path
from xml.sax.saxutils import escape

KEYDIR = Path(os.environ.get("LOCALAPPDATA", "")) / "dejima" / "tts"
LEAD, TAIL = 0.5, 0.9           # silence before / after the narration within a scene (s)
LABEL = "ナレーション：AI音声合成"
FONT = "C\\:/Windows/Fonts/YuGothM.ttc"

SAMPLE_SCENES = 1

SPEED = float(os.environ.get("TTS_SPEED", "1.3"))   # OpenAI speech speed (1.0 = default); 1.3 is about news pace
STYLE = ("ニュース番組のアナウンサーのように、はきはきとした標準的なテンポで読む日本語のナレーション。"
         "研究紹介・技術解説として落ち着いた声色を保ちつつ、間は短めにして間延びさせない。"
         "専門用語ははっきりと発音する。")


def tool(name: str) -> str:
    p = shutil.which(name)
    if p:
        return p
    for c in (Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft/WinGet/Packages").glob(f"Gyan.FFmpeg*/*/bin/{name}.exe"):
        return str(c)
    sys.exit(f"{name} not found")


FFMPEG, FFPROBE = tool("ffmpeg"), tool("ffprobe")


def secret(env: str, fname: str, line: int = 0) -> str:
    v = os.environ.get(env)
    if v:
        return v.strip()
    f = KEYDIR / fname
    if f.exists():
        lines = f.read_text(encoding="utf-8-sig").splitlines()
        if len(lines) > line and lines[line].strip():
            return lines[line].strip()
    sys.exit(f"missing credential: set {env} or put it in {f} (line {line + 1})")


def post(url: str, headers: dict, body: bytes) -> bytes:
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.read()
    except urllib.error.HTTPError as e:   # the error text of the service, never the request headers
        try:   # report only the error code / type: a service may echo part of the key in its message
            err = json.loads(e.read()).get("error", {})
            info = err.get("code") or err.get("type") or "" if isinstance(err, dict) else ""
        except Exception:
            info = ""
        sys.exit(f"TTS request failed: HTTP {e.code} {info}")


def synth_azure(text: str, voice: str | None) -> tuple[bytes, str]:
    key, region = secret("AZURE_SPEECH_KEY", "azure.key", 0), secret("AZURE_SPEECH_REGION", "azure.key", 1)
    voice = voice or "ja-JP-NanamiNeural"
    ssml = (f'<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" '
            f'xmlns:mstts="https://www.w3.org/2001/mstts" xml:lang="ja-JP"><voice name="{voice}">'
            f'<prosody rate="-6%">{escape(text)}</prosody></voice></speak>')
    audio = post(f"https://{region}.tts.speech.microsoft.com/cognitiveservices/v1",
                 {"Ocp-Apim-Subscription-Key": key, "Content-Type": "application/ssml+xml",
                  "X-Microsoft-OutputFormat": "riff-48khz-16bit-mono-pcm", "User-Agent": "tts-narration"},
                 ssml.encode("utf-8"))
    return audio, "wav"


def synth_openai(text: str, voice: str | None) -> tuple[bytes, str]:
    key = secret("OPENAI_API_KEY", "openai.key")
    body = {"model": "gpt-4o-mini-tts", "voice": voice or "sage", "input": text, "instructions": STYLE,
            "speed": SPEED, "response_format": "wav"}
    audio = post("https://api.openai.com/v1/audio/speech",
                 {"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
                 json.dumps(body, ensure_ascii=False).encode("utf-8"))
    return audio, "wav"


def synth_elevenlabs(text: str, voice: str | None) -> tuple[bytes, str]:
    key = secret("ELEVENLABS_API_KEY", "elevenlabs.key")
    if not voice:
        sys.exit("elevenlabs: pass --voice <voice id> (a Japanese-capable voice from your voice library)")
    body = {"text": text, "model_id": "eleven_multilingual_v2", "language_code": "ja",
            "voice_settings": {"stability": 0.6, "similarity_boost": 0.75, "style": 0.1, "speed": 0.95}}
    audio = post(f"https://api.elevenlabs.io/v1/text-to-speech/{voice}?output_format=mp3_44100_192",
                 {"xi-api-key": key, "Content-Type": "application/json", "Accept": "audio/mpeg"},
                 json.dumps(body, ensure_ascii=False).encode("utf-8"))
    return audio, "mp3"


def synth_sapi(text: str, voice: str | None) -> tuple[bytes, str]:
    with tempfile.TemporaryDirectory() as d:
        wav, txt = Path(d) / "s.wav", Path(d) / "s.txt"
        txt.write_text(text, encoding="utf-8")
        ps = ("Add-Type -AssemblyName System.Speech; $s=New-Object System.Speech.Synthesis.SpeechSynthesizer;"
              f"$s.SelectVoice('{voice or 'Microsoft Haruka Desktop'}'); $s.SetOutputToWaveFile('{wav}');"
              f"$s.Speak([IO.File]::ReadAllText('{txt}',[Text.Encoding]::UTF8)); $s.Dispose()")
        subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True)
        return wav.read_bytes(), "wav"


def synth_edge(text: str, voice: str | None) -> tuple[bytes, str]:
    """Microsoft Edge speech service through the edge-tts package (no API key), as in Ultraverse-demo."""
    import asyncio
    import edge_tts
    rate = os.environ.get("TTS_RATE", "+0%")

    async def run() -> bytes:
        buf = bytearray()
        async for chunk in edge_tts.Communicate(text, voice or "ja-JP-NanamiNeural", rate=rate).stream():
            if chunk["type"] == "audio":
                buf.extend(chunk["data"])
        return bytes(buf)
    audio = asyncio.run(run())
    if not audio:
        sys.exit("edge-tts returned no audio (network access to the Microsoft Edge speech service is required)")
    return audio, "mp3"


def synth_openjtalk(text: str, voice: str | None) -> tuple[bytes, str]:
    with tempfile.TemporaryDirectory() as d:
        wav, txt = Path(d) / "s.wav", Path(d) / "s.txt"
        txt.write_text(text, encoding="utf-8")
        subprocess.run(["open_jtalk", "-x", "/var/lib/mecab/dic/open-jtalk/naist-jdic", "-m",
                        "/usr/share/hts-voice/nitech-jp-atr503-m001/nitech_jp_atr503_m001.htsvoice",
                        "-ow", str(wav), str(txt)], check=True)
        return wav.read_bytes(), "wav"


SERVICES = {"edge": synth_edge, "openjtalk": synth_openjtalk, "azure": synth_azure, "openai": synth_openai, "elevenlabs": synth_elevenlabs, "sapi": synth_sapi}


def duration(path: Path) -> float:
    out = subprocess.run([FFPROBE, "-v", "error", "-show_entries", "format=duration", "-of",
                          "default=nw=1:nk=1", str(path)], capture_output=True, text=True, check=True).stdout
    return float(out.strip())


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--service", default="edge", choices=SERVICES)
    ap.add_argument("--voice")
    ap.add_argument("--sample", action="store_true", help="only the first scene (about 20 s)")
    ap.add_argument("--out")
    ap.add_argument("--video", required=True, help="MP4 exported from the video page (silent)")
    ap.add_argument("--scenes", required=True, help="JSON: [[start, end or null, narration], ...]")
    a = ap.parse_args()
    SRC = Path(a.video)
    SCENES = json.loads(Path(a.scenes).read_text(encoding="utf-8"))["scenes"]
    vdur = duration(SRC)
    SCENES = [(s, vdur if e is None else min(e, vdur), t) for s, e, t in SCENES if s < vdur]
    scenes = SCENES[:SAMPLE_SCENES] if a.sample else SCENES
    suffix = "_sample" if a.sample else ""
    tag = "TEST" if a.service in ("sapi", "openjtalk") else "TTS"
    out = Path(a.out) if a.out else SRC.with_name(f"{SRC.stem}_JA_{tag}{suffix}.mp4")
    if out.resolve() == SRC.resolve():
        sys.exit("refusing to overwrite the original video")

    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        plan, t = [], 0.0
        for i, (s, e, text) in enumerate(scenes):
            if text.strip():
                audio, ext = SERVICES[a.service](text, a.voice)
                f = d / f"n{i:02}.{ext}"
                f.write_bytes(audio)
                dur = duration(f)
            else:   # a scene without narration: silence
                f, dur = None, 0.0
            length = max(e - s, LEAD + dur + TAIL) if f else e - s
            plan.append({"i": i, "src": (s, e), "new_start": round(t, 3), "len": round(length, 3),
                         "hold": round(length - (e - s), 3), "speech": round(dur, 2), "file": f})
            t += length
        for p in plan:
            print(f"scene {p['i']}: {p['src'][0]:>3}-{p['src'][1]:>3}s -> starts {p['new_start']:6.2f}s, "
                  f"{p['len']:5.2f}s (held +{p['hold']:.2f}s), narration {p['speech']:.2f}s")
        total = t

        # video: each scene trimmed from the original and lengthened by holding its last frame, then the label
        # (one input per scene, so that scenes may be listed in any order without buffering the whole video)
        vf, inputs = [], []
        for p in plan:
            s, e = p["src"]
            inputs += ["-ss", f"{s:.3f}", "-t", f"{e - s:.3f}", "-i", str(SRC)]
            chain = f"[{p['i']}:v]setpts=PTS-STARTPTS"
            if p["hold"] > 0.001:
                chain += f",tpad=stop_mode=clone:stop_duration={p['hold']}"
            vf.append(chain + f"[v{p['i']}]")
        label = (f",drawtext=fontfile='{FONT}':text='{LABEL}':fontsize=h/40:fontcolor=white:"
                 "box=1:boxcolor=0x04372A@0.85:boxborderw=7:x=w-tw-22:y=20") if Path(FONT.replace("\\:", ":")).exists() else ""
        vf.append("".join(f"[v{p['i']}]" for p in plan) + f"concat=n={len(plan)}:v=1:a=0{label}[vout]")
        # audio: each narration cleaned (high-quality resampling, rumble cut, spectral denoise, a gentle gate that
        # lowers hiss in pauses by 18 dB without cutting word ends) and placed LEAD seconds into its (new) scene
        af, ain = [], []
        spoken = [p for p in plan if p["file"]]
        for k, p in enumerate(spoken):
            ain += ["-i", str(p["file"])]
            ms = int((p["new_start"] + LEAD) * 1000)
            af.append(f"[{k}:a]aresample=48000:resampler=soxr:precision=28,aformat=channel_layouts=mono,"
                      "highpass=f=70,afftdn=nr=10:nf=-50:tn=1,"
                      "agate=threshold=0.006:ratio=3:range=0.125:attack=3:release=180,"
                      f"adelay={ms}[a{p['i']}]")
        af.append("".join(f"[a{p['i']}]" for p in spoken) + f"amix=inputs={len(spoken)}:normalize=0,"
                  f"apad=whole_dur={total:.3f}[aout]")
        narr = d / "narration.wav"
        subprocess.run([FFMPEG, "-hide_banner", "-loglevel", "error", "-y", *ain, "-filter_complex", ";".join(af),
                        "-map", "[aout]", "-c:a", "pcm_s24le", "-t", f"{total:.3f}", str(narr)], check=True)
        # loudness: two-pass, linear (a constant gain; no dynamic boosting of quiet passages / noise)
        meas = subprocess.run([FFMPEG, "-hide_banner", "-i", str(narr), "-af",
                               "loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"],
                              capture_output=True, text=True).stderr
        m = json.loads(meas[meas.rindex("{"):meas.rindex("}") + 1])
        norm = (f"loudnorm=I=-16:TP=-1.5:LRA=11:linear=true:measured_I={m['input_i']}:"
                f"measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:"
                f"offset={m['target_offset']},aresample=48000:resampler=soxr")
        inputs += ["-i", str(narr)]
        vf.append(f"[{len(plan)}:a]{norm}[aout]")
        cmd = [FFMPEG, "-hide_banner", "-loglevel", "error", "-y", *inputs, "-filter_complex", ";".join(vf),
               "-map", "[vout]", "-map", "[aout]", "-c:v", "libx264", "-preset", "slow", "-crf", "18",
               "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-t", f"{total:.3f}",
               "-movflags", "+faststart", str(out)]
        subprocess.run(cmd, check=True)
        (out.with_suffix(".timing.json")).write_text(json.dumps(
            [{k: v for k, v in p.items() if k != "file"} for p in plan], ensure_ascii=False, indent=1),
            encoding="utf-8")
    print(f"saved: {out}  ({total:.1f} s)")


if __name__ == "__main__":
    main()
