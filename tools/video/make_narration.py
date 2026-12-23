"""
解説動画のナレーション(VOICEVOX)を作り、BGM と重ねて 1 本の音声にする

    python tools/video/make_narration.py <bgm.wav> <out.wav> [--engine http://127.0.0.1:50021] [--speaker 30]

- VOICEVOX ENGINE(docker: voicevox/voicevox_engine:cpu-latest、ポート 50021)に台本を 1 行ずつ読ませる
- 話者の既定は No.7(アナウンス、style id 30)。クレジットは「VOICEVOX:No.7」
- 台本の時刻(秒)は tools/video/nirvana_explainer.js の録画の字幕に合わせてある
- 読み上げの間は BGM を下げる(ダッキング)。次の行と重なりそうなら少し速く読ませる
"""
import argparse
import io
import urllib.parse
import json
import urllib.request
import wave

import numpy as np

SR = 44100

# (読み始める秒, 文, 次の場面まで使える秒)
SCRIPT = [
    (2.4, 'ニルヴァーナは、ネットワークの「いま」を、スリーディーで見せる監視画面です。', 6.8),
    (9.9, 'アイピーアドレスの空間をパネルで表し、装置は柱、通信は流れる粒で描きます。'
          'どこからどこへ、どれだけ流れているかが、ひと目で分かります。', 11.4),
    (22.0, 'こちらは、四台のルーターを、オーエスピーエフでつないだラボです。'
           'リンクの太さと、粒の速さが、そのまま流量を表しています。', 14.3),
    (37.0, 'ここで、ルーター3とルーター4のあいだのリンクを止めます。'
           '数秒でリンクダウンを検知し、警告の印と、どの経路で気づいたかを示します。', 15.0),
    (52.7, 'オーエスピーエフの画面では、切れたリンクを避けた最短経路が見えます。', 7.3),
    (60.7, 'リンクを戻すと、復旧したことも、「情」として知らせます。', 7.5),
    (68.9, '短い間に、アップとダウンを繰り返すと、フラップとして「注意」を出します。', 18.5),
    (88.4, '次は、スパニングツリーの無い、スイッチ三台です。', 9.8),
    (99.0, '輪をつないだ瞬間に、エルツーループを検知します。'
           '輪が赤く脈打ち、流量が一気に跳ね上がります。', 11.4),
    (111.1, '同じマックアドレスが、ポートのあいだを行き来する、マックフラップのログが注意として現れ、'
            'シーピーユーの負荷も上がっていきます。', 15.4),
    (127.2, 'ストームコントロールでポートを止めると、輪が切れて、ループは解消します。'
            '何で止めたのかまで、記録に残ります。', 20.6),
    (148.3, '気づく。場所が分かる。戻ったことまで分かる。それが、ニルヴァーナです。', 7.0),
]


def _post(url, data=None, ctype='application/json'):
    req = urllib.request.Request(url, data=data, method='POST', headers={'Content-Type': ctype})
    op = urllib.request.build_opener(urllib.request.ProxyHandler({}))   # 127.0.0.1 にプロキシを通さない
    with op.open(req, timeout=120) as r:
        return r.read()


def synth(engine, speaker, text, speed=1.0):
    q = json.loads(_post(f'{engine}/audio_query?speaker={speaker}&text={urllib.parse.quote(text)}'))
    q.update(speedScale=speed, prePhonemeLength=0.05, postPhonemeLength=0.15, volumeScale=1.0)
    wav = _post(f'{engine}/synthesis?speaker={speaker}', json.dumps(q).encode())
    with wave.open(io.BytesIO(wav)) as w:
        sr, n = w.getframerate(), w.getnframes()
        x = np.frombuffer(w.readframes(n), dtype='<i2').astype(np.float32) / 32768
        if w.getnchannels() == 2:
            x = x.reshape(-1, 2).mean(1)
    # 44.1kHz に揃える
    t_new = np.arange(int(len(x) * SR / sr)) / SR
    return np.interp(t_new, np.arange(len(x)) / sr, x)


def read_wav(path):
    with wave.open(path) as w:
        x = np.frombuffer(w.readframes(w.getnframes()), dtype='<i2').astype(np.float32) / 32768
        return x.reshape(-1, w.getnchannels())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('bgm')
    ap.add_argument('out')
    ap.add_argument('--engine', default='http://127.0.0.1:50021')
    ap.add_argument('--speaker', type=int, default=30)
    a = ap.parse_args()

    bgm = read_wav(a.bgm)
    if bgm.shape[1] == 1:
        bgm = np.repeat(bgm, 2, 1)
    n = len(bgm)
    voice = np.zeros(n, dtype=np.float32)
    duck = np.zeros(n, dtype=np.float32)
    for at, text, room in SCRIPT:
        speed = 1.0
        clip = synth(a.engine, a.speaker, text, speed)
        while len(clip) / SR > room - 0.3 and speed < 1.3:      # 次の場面にかかるなら少し速く
            speed = round(speed + 0.05, 2)
            clip = synth(a.engine, a.speaker, text, speed)
        i = int(at * SR)
        clip = clip[:max(0, n - i)]
        voice[i:i + len(clip)] += clip
        duck[i:i + len(clip)] = 1
        print(f'{at:6.1f}s  {len(clip) / SR:4.1f}s / {room:4.1f}s  x{speed}  {text[:24]}…')
    # ダッキング: 読み上げの間は BGM を約 -9dB に、なめらかに上げ下げ(0.3 秒)
    k = int(0.3 * SR)
    duck = np.convolve(duck, np.ones(k) / k, mode='same')
    g = 1 - 0.65 * np.clip(duck, 0, 1)
    peak_v = np.max(np.abs(voice)) or 1
    voice = voice / peak_v * 0.85
    mix = bgm * g[:, None] * 0.8 + voice[:, None]
    mix = np.tanh(mix * 1.05) * 0.95
    pcm = (np.clip(mix, -1, 1) * 32767).astype('<i2')
    with wave.open(a.out, 'wb') as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    print(a.out)


if __name__ == '__main__':
    main()
