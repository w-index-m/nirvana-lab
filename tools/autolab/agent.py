"""AI のエージェント(1 手ずつ JSON で答える)と、試験用の台本エージェント。

1 手の形(STEP_SCHEMA):
  phase       observe(症状を見る)/ isolate(原因を絞る)/ fix(直す)/ verify(直ったか見る)
  thought     いま考えていること(短く)
  hypothesis  いまの仮説(無ければ空)
  intent      {given: 分かっていること, target: 何に対して, expected: 何が見えるはずか, purpose: なぜ見るか}
  action      show(確認のコマンド)/ config(設定)/ done(直った)/ give_up(あきらめる)
  device      R1 など
  commands    コマンドの並び(config は configure terminal と end を付けずに書く)
"""
import json

STEP_SCHEMA = {
    'type': 'object',
    'properties': {
        'phase': {'type': 'string', 'enum': ['observe', 'isolate', 'fix', 'verify']},
        'thought': {'type': 'string'},
        'hypothesis': {'type': 'string'},
        'intent': {'type': 'object', 'properties': {
            'given': {'type': 'string'}, 'target': {'type': 'string'},
            'expected': {'type': 'string'}, 'purpose': {'type': 'string'}},
            'required': ['given', 'target', 'expected', 'purpose'], 'additionalProperties': False},
        'action': {'type': 'string', 'enum': ['show', 'config', 'done', 'give_up']},
        'device': {'type': 'string'},
        'commands': {'type': 'array', 'items': {'type': 'string'}},
    },
    'required': ['phase', 'thought', 'hypothesis', 'intent', 'action', 'device', 'commands'],
    'additionalProperties': False,
}

SYSTEM = """あなたはネットワークの障害対応エンジニアです。エミュレータ上のラボで、チケットの障害の原因を見つけて直します。
進め方は 4 段階を繰り返します: observe(症状を自分で確かめる)→ isolate(show で原因を 1 つに絞る)→ fix(最小限の設定変更)→ verify(直ったか確かめる)。
決まりごと:
- 1 回の返答で 1 手だけ。1 手のコマンドは 1 台に対して 5 個まで。
- action=show は show / ping / traceroute だけ。action=config は設定行だけを書く(configure terminal と end は自動で付く)。
- 推測で設定を変えない。設定を変える前に、原因を show の出力で確かめる。
- 直す範囲は最小限に。チケットの制約(例: 認証を外さない)を守る。静的経路や再配布で迂回しない。
- reload・write erase・ルーティングプロセスの削除などは実行されない。
- 直ったと判断したら action=done(device は空、commands は空)。判断できなければ action=give_up。
- 同じコマンドを繰り返さない。結果が変わらないなら別の観点で調べる。
- 答えは JSON オブジェクトだけ。"""


def first_message(scenario, labels):
    return (f"チケット: {scenario['ticket'].strip()}\n\n{scenario.get('ticket_common', '').strip()}\n"
            f"操作できる装置: {', '.join(labels)}\n最初の 1 手を JSON で答えてください。")


def observation(result):
    """1 手の結果を AI に返す文"""
    if result.get('rejected'):
        return f"実行しませんでした: {result['rejected']}。別の方法を考えてください。"
    parts = []
    for c, out in result.get('outputs', []):
        out = out if len(out) <= 3000 else out[:3000] + '\n…(長いので切りました)'
        parts.append(f"{result['device']}# {c}\n{out}")
    tail = result.get('note', '')
    return '\n\n'.join(parts) + (f"\n\n{tail}" if tail else '') + '\n\n次の 1 手を JSON で答えてください。'


class AIAgent:
    """ChatLLM で 1 手ずつ決める。会話は system + (assistant=前の手, user=結果) の繰り返し"""

    kind = 'ai'

    def __init__(self, llm, max_history=16):
        self.llm = llm
        self.max_history = max_history
        self.messages = []

    def start(self, scenario, labels):
        self.messages = [{'role': 'user', 'content': first_message(scenario, labels)}]

    def next_step(self):
        msgs = self.messages
        if len(msgs) > self.max_history:
            # 最初のチケットは残し、古いやり取りを要約の 1 行に置き換える
            dropped = (len(msgs) - self.max_history) // 2 * 2
            msgs = [msgs[0], {'role': 'assistant', 'content': '{"note": "(古い手は省略)"}'},
                    {'role': 'user', 'content': f'(古い {dropped // 2} 手の結果は省略しました。証跡は残っています)'}] + msgs[1 + dropped:]
        step = self.llm.ask(SYSTEM, msgs, STEP_SCHEMA)
        self.messages.append({'role': 'assistant', 'content': json.dumps(step, ensure_ascii=False)})
        return step

    def observe(self, text):
        self.messages.append({'role': 'user', 'content': text})


class ScriptedAgent:
    """台本どおりに動く(テスト用・課題の確認用)。steps は STEP_SCHEMA の dict の並び"""

    kind = 'scripted'

    def __init__(self, steps):
        self.steps = list(steps)
        self.seen = []

    def start(self, scenario, labels):
        self.i = 0

    def next_step(self):
        if self.i >= len(self.steps):
            return {'phase': 'verify', 'thought': '台本の終わり', 'hypothesis': '', 'intent': _intent('', '', '', ''),
                    'action': 'give_up', 'device': '', 'commands': []}
        s = self.steps[self.i]
        self.i += 1
        return s

    def observe(self, text):
        self.seen.append(text)


def _intent(given, target, expected, purpose):
    return {'given': given, 'target': target, 'expected': expected, 'purpose': purpose}


def golden_agent(scenario):
    """課題の正解を、観察 → 修正 → done の順で入れる(課題そのものが解けるかの確認用)"""
    steps = []
    for lb in scenario['_labels']:
        steps.append({'phase': 'observe', 'thought': '症状を見る', 'hypothesis': '',
                      'intent': _intent(scenario['ticket'].strip()[:80], lb, 'OSPF の隣接と経路', '症状の確認'),
                      'action': 'show', 'device': lb, 'commands': ['show ip ospf neighbor', 'show ip route ospf']})
    for lb, lines in scenario.get('golden', {}).items():
        steps.append({'phase': 'fix', 'thought': '正解の修正', 'hypothesis': scenario.get('title', ''),
                      'intent': _intent('正解', lb, '隣接と経路が戻る', '修正'),
                      'action': 'config', 'device': lb, 'commands': list(lines)})
    steps.append({'phase': 'verify', 'thought': '直ったはず', 'hypothesis': '', 'intent': _intent('', '', '', ''),
                  'action': 'done', 'device': '', 'commands': []})
    return ScriptedAgent(steps)
