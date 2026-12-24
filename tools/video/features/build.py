"""
実装機能の紹介動画を作る(台本 script_ja.json / script_en.json → 声・時刻表・BGM → 画面の録画 → mp4)

    python tools/video/features/build.py <作業フォルダ> <出力.mp4> [--engine http://127.0.0.1:50021] [--speaker 30] [--audio-only]
                                             [--script latency] [--lang en --kokoro-dir <モデルのフォルダ>]

- 台本の s は字幕、r は VOICEVOX に渡す読み(読み間違えやすい語はカタカナ)
- 英語版の声は Kokoro(make_narration.py の説明を参照)
- 読み上げの長さから場面の時刻を決めるので、台本を直して流すだけで画面も合う
- 画面は page.html(図・実機の画像・解説動画の切り抜き)を record.js(Playwright)で録画する
  録画の頭の紫の画面を目印に、画と音の始まりをそろえる
"""
import argparse
import hashlib
import json
import pathlib
import subprocess
import sys
import wave

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parent))
import make_bgm  # noqa: E402
from make_narration import SR, Kokoro, synth  # noqa: E402

LEAD, GAP, TAIL = 0.8, 0.35, 0.9        # 場面の頭・文の間・場面の終わり(秒)


def say(work, a, text):
    """同じ文は前に作った声を使う(台本を少し直すたびに全部作り直さない)"""
    who = a.voice if a.lang == 'en' else a.speaker
    p = work / ('v-' + hashlib.sha1(f'{who}|{text}'.encode()).hexdigest()[:16] + '.npy')
    if not p.exists():
        if a.lang == 'en':
            a.kokoro = getattr(a, 'kokoro', None) or Kokoro(a.kokoro_dir, a.voice)
        np.save(p, a.kokoro(text, 1.0) if a.lang == 'en' else synth(a.engine, a.speaker, text, 1.0))
    return np.load(p)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('work')
    ap.add_argument('out')
    ap.add_argument('--engine', default='http://127.0.0.1:50021')
    ap.add_argument('--speaker', type=int, default=30)
    ap.add_argument('--audio-only', action='store_true')
    ap.add_argument('--lang', choices=['ja', 'en'], default='ja')
    ap.add_argument('--script', default='script', help='台本の名前(script → script_ja.json、latency → latency_ja.json)')
    ap.add_argument('--kokoro-dir', default='.')
    ap.add_argument('--voice', default='af_heart')
    a = ap.parse_args()
    w = pathlib.Path(a.work)
    w.mkdir(parents=True, exist_ok=True)
    d = json.loads((HERE / f'{a.script}_{a.lang}.json').read_text(encoding='utf-8'))

    t, clips = 0.0, []
    for s in d['scenes']:
        s['at'] = t
        t += LEAD
        for ln in s['lines']:
            x = say(w, a, ln['r'])
            ln['at'], ln['dur'] = round(t, 3), round(len(x) / SR, 3)
            clips.append((t, x))
            t += len(x) / SR + GAP
        t += TAIL - GAP
    d['length'] = t = t + 2.0
    (w / 'timeline.json').write_text(json.dumps(d, ensure_ascii=False), encoding='utf-8')
    print(f'長さ {t:.1f} 秒')

    n = int(t * SR)
    voice, duck = np.zeros(n), np.zeros(n)
    for at, x in clips:
        i = int(at * SR)
        voice[i:i + len(x)] += x
        duck[i:i + len(x)] = 1
    end = t + 100                        # 使わない曲調は動画の外へ
    make_bgm.SECTIONS.update({k: end for k in make_bgm.SECTIONS})
    make_bgm.SECTIONS.update(intro=0, calm=d['scenes'][1]['at'], outro=d['scenes'][-1]['at'])
    bgm = make_bgm.build(t)[:n]
    k = int(0.3 * SR)
    c = np.concatenate([[0.0], np.cumsum(np.pad(duck, (k // 2, k - 1 - k // 2)))])      # k 個の移動平均(畳み込みより速い)
    duck = (c[k:] - c[:-k]) / k
    mix = bgm * (1 - 0.6 * np.clip(duck, 0, 1))[:, None] * 0.5 + (voice / np.abs(voice).max() * 0.85)[:, None]
    with wave.open(str(w / 'mix.wav'), 'wb') as f:
        f.setnchannels(2)
        f.setsampwidth(2)
        f.setframerate(SR)
        f.writeframes((np.clip(np.tanh(mix * 1.05) * 0.95, -1, 1) * 32767).astype('<i2').tobytes())
    if a.audio_only:
        return

    ff = ['ffmpeg', '-loglevel', 'error', '-y']
    for s in d['scenes']:                # 解説動画の切り抜き(Chromium で再生できる webm、字幕の部分は落とす)
        for i, at in enumerate(s.get('cuts', [])):
            subprocess.run(ff + ['-ss', str(at), '-t', '14', '-i', str(ROOT / d.get('clip', 'docs/videos/nirvana-explainer.mp4')), '-an',
                                 '-vf', 'crop=1280:548:0:0', '-c:v', 'libvpx', '-b:v', '4M', '-deadline', 'realtime',
                                 str(w / f"{s['id']}{i}.webm")], check=True)
    r = subprocess.run(['node', str(HERE / 'record.js'), str(w), str(ROOT)], check=True, capture_output=True, text=True)
    print(r.stdout)
    webm = r.stdout.strip().splitlines()[-1].split(' ', 1)[1]
    raw = subprocess.run(['ffmpeg', '-loglevel', 'error', '-t', '20', '-i', webm, '-vf', 'fps=50,scale=1:1', '-pix_fmt', 'rgb24',
                          '-f', 'rawvideo', '-'], check=True, capture_output=True).stdout
    px = np.frombuffer(raw, np.uint8).reshape(-1, 3).astype(int)
    mag = np.where((px[:, 0] > 180) & (px[:, 1] < 80) & (px[:, 2] > 180))[0]
    start = (mag[-1] + 1) / 50
    print(f'画の始まり {start:.2f} 秒')
    subprocess.run(ff + ['-ss', f'{start:.2f}', '-i', webm, '-i', str(w / 'mix.wav'), '-t', f'{t:.2f}', '-vf', 'fps=25',
                         '-af', 'loudnorm=I=-16:TP=-1.5:LRA=11', '-ar', '44100', '-c:v', 'libx264', '-preset', 'medium', '-crf', '26',
                         '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '128k', '-movflags', '+faststart', a.out], check=True)
    print(a.out)


if __name__ == '__main__':
    main()
