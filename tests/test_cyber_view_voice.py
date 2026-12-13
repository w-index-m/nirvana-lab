"""/cyber-view の読み上げ(リンクダウン・復旧・応答なしを声で知らせる)"""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HTML = open(os.path.join(ROOT, 'static', 'cyber_view.html'), encoding='utf-8').read()


def test_voice_button_and_toggle():
    assert 'id="zVoice"' in HTML and '>声</button>' in HTML
    assert "localStorage.getItem('cvVoice')" in HTML and "get('voice') === '1'" in HTML
    assert 'window.__cvVoice' in HTML


def test_voice_reads_link_down_recovery_and_lost():
    # 警報(link_down・snmp_lost・bgp_down)と「情」(link_up・snmp_ok・bgp_up)の両方から読む
    assert "a.rule === 'link_down' || a.rule === 'snmp_lost' || a.rule === 'bgp_down') announce(a.rule, a)" in HTML
    assert "e.kind === 'link_up' || e.kind === 'snmp_ok' || e.kind === 'bgp_up') announce(e.kind, e)" in HTML
    for s in ('リンクダウンしました。', 'リンクが復旧しました。', 'から応答がありません', 'の応答が戻りました'):
        assert s in HTML


def test_voice_is_local_deduped_and_batched():
    assert 'SpeechSynthesisUtterance' in HTML and "u.lang = 'ja-JP'" in HTML      # ブラウザの音声合成だけ(送信なし)
    assert 'now - voice.last[key] < 60000' in HTML                                # 同じものは 1 分に 1 回
    assert 'setTimeout(flushVoice, 3000)' in HTML and 'リンクダウンが ${down} 件' in HTML   # 重なったらまとめる
    assert 'speechSynthesis.speaking' in HTML                                      # 読んでいる最中はためる
    assert 'v.localService' in HTML                                                # PC の中で作る声を優先
    assert "'ギガビット '" in HTML and "replace(/[\\/.:]/g, ' ')" in HTML           # Gi0/0/1 を読みやすく
