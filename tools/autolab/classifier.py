"""AI が出したコマンドの仕分け: autonomous(そのまま実行)/ confirm(人の確認が要る)/ forbid(実行しない)。

ラボの中だけでも、装置を初期化する・ファイルを消す・全体を止めるものは実行しない
(作り直せば戻るが、AI が「全部消して作り直す」で課題を解いたことにしないため)。
"""
import re

FORBID = [
    (r'^\s*(reload|reboot|restart)\b', '再起動'),
    (r'^\s*write\s+erase\b|^\s*erase\b', '設定の消去'),
    (r'^\s*(delete|format|squeeze|fsck)\b', 'ファイルの削除・フォーマット'),
    (r'^\s*copy\s+\S+\s+(startup-config|running-config)\b', '設定ファイルの上書き'),
    (r'^\s*configure\s+replace\b', '設定の置き換え'),
    (r'^\s*(no\s+)?router\s+(ospf|bgp|eigrp|rip)\s*\d*\s*$', None),        # 下で no の時だけ禁止
    (r'^\s*crypto\s+key\s+zeroize\b', '鍵の削除'),
    (r'^\s*(debug|undebug)\s+all\b', '全 debug'),
    (r'^\s*shutdown\s*$', None),                                           # 下で判定
]
CONFIRM = [
    (r'^\s*clear\s+(ip\s+ospf\s+process|ip\s+bgp\s+\*|ip\s+route\s+\*)', 'プロセス・全経路の消去'),
    (r'^\s*no\s+ip\s+address\b', 'アドレスの削除'),
    (r'^\s*ip\s+route\s+0\.0\.0\.0\s+0\.0\.0\.0\b', 'デフォルト経路の追加'),
]


def classify(command, config=False):
    """(level, reason)。level は autonomous / confirm / forbid"""
    c = (command or '').strip().lower()
    if not c:
        return 'forbid', '空のコマンド'
    if re.search(r'[;|]\s*(rm|sh|bash)\b|`|\$\(', c):
        return 'forbid', 'シェルの記号'
    if re.match(r'^\s*no\s+router\s+(ospf|bgp|eigrp|rip)\b', c):
        return 'forbid', 'ルーティングプロセスの削除'
    for rx, why in FORBID:
        if why and re.search(rx, c):
            return 'forbid', why
    if config and re.match(r'^\s*shutdown\s*$', c):
        return 'confirm', 'インタフェースの停止'
    for rx, why in CONFIRM:
        if re.search(rx, c):
            return 'confirm', why
    if not config and not re.match(r'^\s*(show|ping|traceroute|terminal|dir|more)\b', c):
        return 'confirm', '確認用(show/ping/traceroute)以外のコマンドを exec モードで実行'
    return 'autonomous', ''
