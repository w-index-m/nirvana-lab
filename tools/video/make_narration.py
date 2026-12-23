"""
解説動画のナレーションを作り、BGM と重ねて 1 本の音声にする(日本語は VOICEVOX、英語は Kokoro)

    python tools/video/make_narration.py <bgm.wav> <out.wav> [--engine http://127.0.0.1:50021] [--speaker 30]

- VOICEVOX ENGINE(docker: voicevox/voicevox_engine:cpu-latest、ポート 50021)に台本を 1 行ずつ読ませる
- 話者の既定は No.7(アナウンス、style id 30)。クレジットは「VOICEVOX:No.7」
- 台本の時刻(秒)は tools/video/nirvana_explainer.js の録画の字幕に合わせてある
- 英語版: --lang en --kokoro-dir <kokoro-v1.0.onnx と voices-v1.0.bin のフォルダ>(pip install kokoro-onnx。
  モデルは github.com/thewh1teagle/kokoro-onnx の Releases、Apache 2.0)。声の既定は af_heart(アメリカ英語)
- --marks <marks.txt>: 録画の字幕の時刻に合わせて読み始める(英語版の台本はこれが要る)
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

# 英語版。製品紹介でよく使う型: 困りごと → 製品の一言 → 実演 → 試し方の案内
# (字幕の時刻の印 = marks.txt の行に含まれる文字, そこからの秒, 文)。使える秒は次の行までで決まる
SCRIPT_EN = [
    ('START', 2.6, 'When the network breaks, the first question is always, where? '
                   'Meet Nirvana. It shows you, live, in three D.'),
    ('CAP 01', 0.6, 'Panels map out your I P address space. Devices stand as pillars, and traffic flows between them as particles.'),
    ('CAP 02', 0.6, 'This lab has four routers running O S P F. The width of each link, and the speed of its particles, '
                    'follow the real traffic.'),
    ('CAP 03', 0.6, 'Now we shut down the link between router three and router four. Within seconds, Nirvana raises an alert, '
                    'and shows which sources confirmed it.'),
    ('CAP 04', 0.4, 'On the O S P F screen, you can watch the new shortest path avoid the failed link.'),
    ('CAP 05', 0.6, 'When the link comes back, Nirvana tells you that, too.'),
    ('CAP 06', 0.6, 'If an interface keeps bouncing up and down, Nirvana recognizes the pattern, and flags it as flapping.'),
    ('CAP 07  L2 LOOP Three', 0.5, 'Next, here are three switches, with no spanning tree.'),
    ('CAP 07  L2 LOOP The', 0.4, 'The moment we close the ring, Nirvana detects a layer two loop. The ring pulses red, and traffic spikes.'),
    ('CAP 08', 0.4, 'The same MAC address starts hopping between ports. Those MAC flap logs show up as notices, '
                    'and C P U load climbs.'),
    ('CAP 09', 0.4, 'Storm control then shuts down one port. The ring breaks, the loop clears, '
                    'and Nirvana records exactly what stopped it.'),
    ('CLOSE', 1.0, 'Notice it. Find it. Know when it is fixed. Try Nirvana with your own Zabbix, Libre N M S, or Prometheus.'),
]


def script_from_marks(path, end):
    marks = []
    for line in open(path, encoding='utf-8'):
        t, _, name = line.strip().partition('s ')
        marks.append((float(t), name))
    fin = next((t for t, n in marks if n.startswith('END')), end)
    at = {'START': 0.0, 'CLOSE': fin - 8.0}
    starts = []
    for key, off, text in SCRIPT_EN:
        t = at[key] if key in at else next(t for t, n in marks if n.startswith(key))
        starts.append((t + off, text))
    return [(t, text, (starts[i + 1][0] if i + 1 < len(starts) else end) - t) for i, (t, text) in enumerate(starts)]


class Kokoro:
    def __init__(self, folder, voice):
        from kokoro_onnx import Kokoro as K
        self.k, self.voice = K(f'{folder}/kokoro-v1.0.onnx', f'{folder}/voices-v1.0.bin'), voice

    def __call__(self, text, speed):
        x, sr = self.k.create(text, voice=self.voice, speed=speed, lang='en-us')
        t_new = np.arange(int(len(x) * SR / sr)) / SR
        return np.interp(t_new, np.arange(len(x)) / sr, x).astype(np.float32)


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
    ap.add_argument('--lang', choices=['ja', 'en'], default='ja')
    ap.add_argument('--marks')
    ap.add_argument('--kokoro-dir', default='.')
    ap.add_argument('--voice', default='af_heart')
    a = ap.parse_args()
    if a.lang == 'en' and not a.marks:
        ap.error('英語版は --marks <marks.txt> が要ります')

    bgm = read_wav(a.bgm)
    if bgm.shape[1] == 1:
        bgm = np.repeat(bgm, 2, 1)
    n = len(bgm)
    if a.lang == 'en':
        script, say = script_from_marks(a.marks, n / SR), Kokoro(a.kokoro_dir, a.voice)
    else:
        script, say = SCRIPT, lambda text, speed: synth(a.engine, a.speaker, text, speed)
    voice = np.zeros(n, dtype=np.float32)
    duck = np.zeros(n, dtype=np.float32)
    for at, text, room in script:
        speed = 1.0
        clip = say(text, speed)
        while len(clip) / SR > room - 0.3 and speed < 1.3:      # 次の場面にかかるなら少し速く
            speed = round(speed + 0.05, 2)
            clip = say(text, speed)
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
