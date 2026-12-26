"""CPU TTS per scene (NeuTTS -> Piper -> espeak-ng), silence trimmed by auto-editor, timings for Remotion."""
import json
import os
import shutil
import subprocess
import sys
import wave

script, pub, props = sys.argv[1:4]
data = json.load(open(script))
FPS = 30


def neutts(texts, paths):
    # The model is gated on Hugging Face, so it needs an HF_TOKEN secret.
    if not os.environ.get("HF_TOKEN"):
        raise RuntimeError("no HF_TOKEN secret")
    import soundfile as sf
    from neutts import NeuTTSMini
    tts = NeuTTSMini()
    for t, p in zip(texts, paths):
        sf.write(p, tts.infer(t), tts.sample_rate, subtype="PCM_16")


def piper(texts, paths):
    voice, d = "en_US-lessac-medium", os.path.dirname(script)
    subprocess.run([sys.executable, "-m", "piper_tts.download_voices", voice, "--data-dir", d], check=True)
    for t, p in zip(texts, paths):
        subprocess.run([sys.executable, "-m", "piper_tts", "-m", voice, "--data-dir", d, "-f", p, "--", t], check=True)


def espeak(texts, paths):
    for t, p in zip(texts, paths):
        subprocess.run(["espeak-ng", "-s", "155", "-w", p, "--", t], check=True)


def seconds(p):
    with wave.open(p) as w:
        return w.getnframes() / w.getframerate()


texts = [s["text"] for s in data["scenes"]]
raws = [os.path.join(os.path.dirname(script), f"raw_{i}.wav") for i in range(len(texts))]
for engine in (neutts, piper, espeak):
    try:
        engine(texts, raws)
        break
    except Exception as e:                     # any engine failure -> next, lighter engine
        print(f"[tts] {engine.__name__} skipped: {e}", flush=True)
else:
    sys.exit("no TTS engine worked")
print("[tts] engine:", engine.__name__)

for i, (scene, raw) in enumerate(zip(data["scenes"], raws)):
    cut, final = raw.replace("raw_", "cut_"), os.path.join(pub, f"voice_{i}.wav")
    r = subprocess.run(["auto-editor", raw, "--margin", "0.12s", "--no-open", "-o", cut], capture_output=True, text=True)
    trimmed = r.returncode == 0 and os.path.exists(cut) and seconds(cut) > .4 * seconds(raw)
    if not trimmed:
        print(f"[auto-editor] scene {i} kept uncut: {(r.stdout + r.stderr)[-200:]}")
    shutil.copy(cut if trimmed else raw, final)
    print(f"scene {i}: {seconds(raw):.2f}s -> {seconds(final):.2f}s")
    scene["audio"], scene["frames"] = f"voice_{i}.wav", round((seconds(final) + .35) * FPS)
data["engine"] = engine.__name__
json.dump(data, open(props, "w"), ensure_ascii=False)
