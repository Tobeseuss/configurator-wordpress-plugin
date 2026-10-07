"""Audio feedback (v0.9.0) — a DISTINCT sound for every stage of the app.

Design goals:
  * the operator can hear what happens without reading the log — modem found,
    detect ok/fail, apply start, countdown tick, modem back after reboot,
    apply success/fail, installation form, record saved each have their own
    recognizable tone pattern (rising = good news, falling/low = problems);
  * stdlib only: tones are synthesized (sine + soft envelope, low tones get a
    touch of 3rd harmonic so failures sound harsher) and written as small WAV
    files under the system temp dir (cached per preset, generated once);
  * playback is asynchronous and NEVER raises — audio problems must never
    break provisioning (Windows: winsound; POSIX: paplay/aplay/afplay).
"""
import io
import math
import os
import shutil
import struct
import subprocess
import tempfile
import threading
import wave

RATE = 22050
VOLUME = 0.55
_GAP = (0, 30)  # 30 ms silence inserted between notes by _synth

# (frequency Hz, duration ms) sequences — 0 Hz = silence. Every preset is a
# clearly different pattern; long/low/falling = bad, short/high/rising = good.
SOUND_PRESETS = {
    "modem_found": [(880, 130), _GAP, (1318, 200)],                   # watcher: modem plugged in
    "detect_ok": [(784, 100), _GAP, (1046, 150)],                     # manual detect success
    "detect_fail": [(196, 330)],                                      # detect failed / not reachable
    "apply_start": [(659, 90), _GAP, (659, 90)],                      # apply begins
    "countdown_tick": [(1200, 45)],                                   # auto-apply countdown tick
    "countdown_go": [(1568, 140)],                                    # countdown reached zero
    "countdown_cancel": [(660, 90), _GAP, (440, 150)],                # auto-apply cancelled
    "reboot_back": [(740, 90), _GAP, (988, 160)],                     # modem back after reboot
    "apply_success": [(523, 110), (659, 110), (784, 110), (1046, 240)],  # profile applied (C-E-G-C)
    "apply_fail": [(440, 160), (330, 200), (247, 330)],               # apply failed (falling, harsh)
    "form_prompt": [(988, 120), _GAP, (1318, 190)],                   # installation form opened
    "saved": [(1046, 90), _GAP, (784, 150)],                          # installation record saved
}

_lock = threading.Lock()
_cache = {}


def _synth(notes):
    """Render a (freq, ms) sequence into 16-bit mono PCM bytes."""
    frames = bytearray()
    fade = max(1, int(RATE * 0.008))  # 8 ms attack/release kills clicks
    for freq, ms in notes:
        n = int(RATE * ms / 1000.0)
        for i in range(n):
            if freq <= 0:
                frames += struct.pack("<h", 0)
                continue
            t = i / float(RATE)
            v = math.sin(2 * math.pi * freq * t)
            if freq < 300:  # failures are low → add a harsh 3rd harmonic
                v += 0.35 * math.sin(2 * math.pi * 3 * freq * t)
            env = min(1.0, i / fade, (n - i) / fade)
            frames += struct.pack("<h", int(VOLUME * env * v * 32767))
    return bytes(frames)


def _wav_bytes(pcm):
    buf = io.BytesIO()
    w = wave.open(buf, "wb")
    try:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(pcm)
    finally:
        w.close()
    return buf.getvalue()


def preset_path(name):
    """Path of the cached WAV for a preset (generated on first use), or None."""
    if name not in SOUND_PRESETS:
        return None
    with _lock:
        p = _cache.get(name)
        if p and os.path.exists(p):
            return p
        d = os.path.join(tempfile.gettempdir(), "configurator-sounds")
        try:
            os.makedirs(d, exist_ok=True)
            p = os.path.join(d, name + ".wav")
            with open(p, "wb") as f:
                f.write(_wav_bytes(_synth(SOUND_PRESETS[name])))
        except OSError:
            return None
        _cache[name] = p
        return p


def play(name):
    """Fire-and-forget playback of a preset. Returns True when a sound was
    actually handed to an audio backend; never raises."""
    try:
        p = preset_path(name)
        if not p:
            return False
        if os.name == "nt":
            import winsound
            winsound.PlaySound(p, winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
            return True
        for player, args in (("paplay", []), ("aplay", ["-q"]), ("afplay", [])):
            exe = shutil.which(player)
            if exe:
                subprocess.Popen([exe] + args + [p],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                return True
        return False
    except Exception:
        return False
