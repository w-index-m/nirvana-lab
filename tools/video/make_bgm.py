"""
解説動画の BGM を作る(numpy だけで合成する、オリジナルの曲。既存の曲は使っていない)

    python tools/video/make_bgm.py out.wav [長さ秒] [marks.txt]

100 BPM・A マイナー。場面(秒)に合わせて曲調を変える:
  0      イントロ(パッドが立ち上がる)
  9.5    通常: キック・ハイハット・ベース・アルペジオ
  36.5   リンク断: 低いパルスと短いマイナーの和音、警告音 2 回
  60     復旧: 明るい和音のチャイム
  68     フラップ: 細かい刻みとグリッチ
  96     L2 ループ: テンポ感を上げ、ベースを歪ませ、上昇音
  127    遮断: インパクト → 落ち着いて終わる
場面の時刻は tools/video/nirvana_explainer.js の録画(marks.txt)に合わせてある。録り直して時刻がずれたら SECTIONS を直す。
"""
import sys
import wave

import numpy as np

SR = 44100
BPM = 100
BEAT = 60 / BPM
SECTIONS = {'intro': 0, 'calm': 9.5, 'down': 36.5, 'reroute': 52, 'up': 60, 'flap': 68,
            'build': 78, 'loop': 96, 'stop': 127, 'outro': 148}


def sections_from_marks(path):
    """録画の marks.txt(字幕の時刻)に場面を合わせる"""
    rows = []
    for line in open(path, encoding='utf-8'):
        t, _, name = line.strip().partition('s ')
        rows.append((float(t), name))

    def at(key):
        return next(t for t, n in rows if n.startswith(key))
    SECTIONS.update(calm=at('CAP 01'), down=at('CAP 03'), reroute=at('CAP 04'), up=at('CAP 05'), flap=at('CAP 06'),
                    build=at('FLAP DONE'), loop=at('LOOP CLOSED'), stop=at('STORM-CONTROL'), outro=at('END') - 7)


def sec(t):
    """時刻 t の場面名"""
    name = 'intro'
    for k, v in sorted(SECTIONS.items(), key=lambda x: x[1]):
        if t >= v:
            name = k
    return name


def note(n):
    """MIDI 番号 → 周波数"""
    return 440.0 * 2 ** ((n - 69) / 12)


def env(n, a=0.01, r=0.2):
    t = np.arange(n) / SR
    e = np.minimum(1, t / max(a, 1e-4)) * np.exp(-t / max(r, 1e-4))
    return e


def add(buf, start, sig, gain=1.0, pan=0.0):
    i = int(start * SR)
    if i >= len(buf) or i < 0:
        return
    sig = sig[:len(buf) - i]
    left, right = np.sqrt((1 - pan) / 2), np.sqrt((1 + pan) / 2)
    buf[i:i + len(sig), 0] += sig * gain * left
    buf[i:i + len(sig), 1] += sig * gain * right


def osc(freq, dur, kind='sine', detune=0.0):
    t = np.arange(int(dur * SR)) / SR
    ph = 2 * np.pi * freq * t
    if kind == 'saw':
        s = 2 * ((freq * t) % 1) - 1
        if detune:
            s = 0.5 * s + 0.5 * (2 * ((freq * (1 + detune) * t) % 1) - 1)
        return s
    if kind == 'square':
        return np.sign(np.sin(ph))
    if kind == 'tri':
        return 2 * np.abs(2 * ((freq * t) % 1) - 1) - 1
    return np.sin(ph)


def lowpass(x, cutoff):
    """FFT でなだらかに高い音を削る(1 次のローパスと同じ形の特性)"""
    n = len(x)
    if n < 2:
        return x
    f = np.fft.rfftfreq(n, 1 / SR)
    return np.fft.irfft(np.fft.rfft(x) / np.sqrt(1 + (f / cutoff) ** 2), n)


def kick(dur=0.35):
    t = np.arange(int(dur * SR)) / SR
    f = 50 + 90 * np.exp(-t * 30)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 9)


def hat(dur=0.05, rng=np.random.default_rng(7)):
    n = int(dur * SR)
    x = rng.standard_normal(n)
    x = x - lowpass(x, 6000)
    return x * env(n, 0.001, dur / 3)


def snare(dur=0.18, rng=np.random.default_rng(3)):
    n = int(dur * SR)
    return (rng.standard_normal(n) * 0.6 + osc(190, dur) * 0.4) * env(n, 0.001, 0.05)


# A マイナーの進行: Am - F - C - G(1 小節ずつ)
CHORDS = [(57, 60, 64), (53, 57, 60), (48, 52, 55), (55, 59, 62)]
TENSE = [(57, 60, 63), (56, 59, 62)]          # 減和音ぎみ(断・ループ)


def build(length):
    buf = np.zeros((int(length * SR) + SR, 2))
    bar = BEAT * 4
    t = 0.0
    step = BEAT / 4                     # 16 分
    i = 0
    while t < length:
        s = sec(t)
        b16 = i % 16
        bar_no = int(t / bar)
        chord = CHORDS[bar_no % 4]
        if s in ('down', 'loop'):
            chord = TENSE[bar_no % 2]
        # パッド(小節の頭で長く鳴らす)
        if b16 == 0:
            pad = sum(osc(note(n), bar * 1.05, 'saw', 0.004) for n in chord) / 3
            pad = lowpass(pad, 900 if s not in ('loop',) else 1600)
            pg = {'intro': 0.16, 'calm': 0.10, 'down': 0.12, 'reroute': 0.10, 'up': 0.12, 'flap': 0.09,
                  'build': 0.11, 'loop': 0.12, 'stop': 0.10, 'outro': 0.14}[s]
            if s == 'intro':
                pg *= min(1, t / 6 + 0.15)
            add(buf, t, pad * env(len(pad), 0.6, bar * 1.2), pg, -0.2)
            add(buf, t + 0.01, pad * env(len(pad), 0.6, bar * 1.2), pg * 0.8, 0.25)
        if s not in ('intro', 'outro'):
            # キック
            kicks = (0, 8) if s not in ('loop', 'flap') else (0, 4, 8, 12)
            if s == 'stop' and t > SECTIONS['stop'] + 8:
                kicks = (0,)
            if b16 in kicks:
                add(buf, t, kick(), 0.55 if s != 'loop' else 0.62)
            if b16 in (4, 12) and s in ('calm', 'reroute', 'build', 'loop', 'flap'):
                add(buf, t, snare(), 0.18)
            # ハイハット
            hat_on = b16 % 2 == 0 if s in ('calm', 'reroute', 'up', 'stop') else True
            if hat_on:
                add(buf, t, hat(), 0.10 if b16 % 4 else 0.14, 0.3 if b16 % 4 else -0.3)
            # ベース(8 分)
            if b16 % 2 == 0:
                root = chord[0] - 24
                bn = root + (7 if b16 in (6, 14) else 0)
                bs = osc(note(bn), step * 1.8, 'saw' if s == 'loop' else 'tri')
                if s == 'loop':
                    bs = np.tanh(bs * 3) * 0.7
                bs = lowpass(bs, 500 if s != 'loop' else 1200)
                add(buf, t, bs * env(len(bs), 0.005, step * 1.2), 0.32)
            # アルペジオ(16 分)
            if s in ('calm', 'reroute', 'up', 'build', 'loop', 'stop'):
                arp = [chord[0] + 12, chord[1] + 12, chord[2] + 12, chord[1] + 24][b16 % 4]
                a = osc(note(arp), step * 1.5, 'square')
                a = lowpass(a, 2500 if s != 'loop' else 3500)
                g = {'loop': 0.05, 'build': 0.045}.get(s, 0.035)
                add(buf, t, a * env(len(a), 0.003, step * 0.6), g, 0.4 if b16 % 2 else -0.4)
            # フラップ: 細かいグリッチ
            if s == 'flap' and b16 in (3, 7, 11, 15):
                g = osc(note(84 + (b16 % 5)), 0.04, 'square')
                add(buf, t, g * env(len(g), 0.001, 0.015), 0.05, 0.6 if b16 % 8 == 3 else -0.6)
            # リンク断: 低いパルス
            if s == 'down' and b16 % 4 == 0:
                p = osc(note(33), step * 3, 'sine')
                add(buf, t, p * env(len(p), 0.005, step), 0.25)
        t += step
        i += 1

    # 合図の音
    def cue(at, notes, gain, kind='sine', dur=0.6):
        for k, n in enumerate(notes):
            s = osc(note(n), dur, kind)
            add(buf, at + k * 0.12, lowpass(s, 3000) * env(len(s), 0.005, dur / 2.5), gain)
    cue(SECTIONS['down'], [76, 72], 0.10, 'square', 0.35)          # 警告 2 回
    cue(SECTIONS['down'] + 0.9, [76, 72], 0.08, 'square', 0.35)
    cue(SECTIONS['up'], [72, 76, 79, 84], 0.09, 'sine', 0.9)        # 復旧のチャイム
    cue(SECTIONS['stop'] + 1.5, [69, 72, 76, 81], 0.08, 'sine', 1.2)  # 解消
    # ループの前の上昇音(ノイズの帯域を上げる)
    rs, rd = SECTIONS['loop'] - 3.0, 3.0
    n = int(rd * SR)
    rng = np.random.default_rng(11)
    x = rng.standard_normal(n)
    ramp = np.linspace(0, 1, n)
    rise = (x - lowpass(x, 800)) * ramp ** 2
    add(buf, rs, rise, 0.12)
    # 遮断のインパクト
    imp = kick(1.2) * 1.2 + rng.standard_normal(int(1.2 * SR)) * env(int(1.2 * SR), 0.001, 0.25) * 0.3
    add(buf, SECTIONS['stop'] + 0.2, imp, 0.45)

    buf = buf[:int(length * SR)]
    # 全体のフェード(頭 1.5 秒・終わり 5 秒)と音量
    fade = np.ones(len(buf))
    fi, fo = int(1.5 * SR), int(5 * SR)
    fade[:fi] = np.linspace(0, 1, fi)
    fade[-fo:] = np.linspace(1, 0, fo)
    buf *= fade[:, None]
    peak = np.max(np.abs(buf)) or 1
    buf = np.tanh(buf / peak * 1.2) * 0.7
    return buf


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else 'bgm.wav'
    length = float(sys.argv[2]) if len(sys.argv) > 2 else 155.5
    if len(sys.argv) > 3:
        sections_from_marks(sys.argv[3])
    buf = build(length)
    pcm = (np.clip(buf, -1, 1) * 32767).astype('<i2')
    with wave.open(out, 'wb') as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    print(out, f'{length:.1f}s')


if __name__ == '__main__':
    main()
