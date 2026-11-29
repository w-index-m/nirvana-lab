"""暴走を止める仕組み。

  HardLimit   手数・作り直しの回数・時間の上限
  Stagnation  同じ装置に同じコマンドを当てて同じ結果が 3 回、または同じ仮説が 4 手続いたら止める
  Supervisor  別の AI に「進んでいるか」を時々聞く。AI が答えられなければ続ける(fail-open)
"""
import hashlib
import re
import time


class HardLimit:
    def __init__(self, max_steps=24, max_reverts=3, max_seconds=1800, clock=time.monotonic):
        self.max_steps, self.max_reverts, self.max_seconds = max_steps, max_reverts, max_seconds
        self.clock = clock
        self.t0 = clock()

    def check(self, steps, reverts):
        if steps >= self.max_steps:
            return f'手数の上限({self.max_steps} 手)'
        if reverts > self.max_reverts:
            return f'作り直しの上限({self.max_reverts} 回)'
        if self.clock() - self.t0 > self.max_seconds:
            return f'時間の上限({self.max_seconds} 秒)'
        return None


def _norm(text):
    return re.sub(r'\d{1,2}:\d{2}:\d{2}|\s+', ' ', (text or '').lower()).strip()


class Stagnation:
    def __init__(self, repeat=3, same_hypothesis=4):
        self.repeat, self.same_hypothesis = repeat, same_hypothesis
        self.seen = {}
        self.hyps = []

    def note(self, device, commands, output, hypothesis=''):
        """止めるべきなら理由を返す"""
        key = (device, tuple(c.strip().lower() for c in commands),
               hashlib.sha1(_norm(output).encode()).hexdigest())
        self.seen[key] = self.seen.get(key, 0) + 1
        if self.seen[key] >= self.repeat:
            return f'同じコマンド({device}: {"; ".join(commands)[:60]})を同じ結果で {self.repeat} 回'
        h = _norm(hypothesis)
        self.hyps.append(h)
        tail = self.hyps[-self.same_hypothesis:]
        if h and len(tail) == self.same_hypothesis and len(set(tail)) == 1:
            return f'同じ仮説のまま {self.same_hypothesis} 手(「{hypothesis[:40]}」)'
        return None

    def reset_outputs(self):
        """作り直した後は同じ show でも結果の意味が変わるので数え直す"""
        self.seen.clear()


SUPERVISOR_SCHEMA = {
    'type': 'object',
    'properties': {'verdict': {'type': 'string', 'enum': ['continue', 'stop']}, 'reason': {'type': 'string'}},
    'required': ['verdict', 'reason'], 'additionalProperties': False,
}


class Supervisor:
    """every 手ごとに、ここまでの手の一覧を見せて続けるか聞く"""

    def __init__(self, llm, every=6):
        self.llm, self.every = llm, every
        self.log = []

    def check(self, step_no, ticket, history):
        if not self.llm or not getattr(self.llm, 'available', False) or step_no == 0 or step_no % self.every:
            return None
        lines = '\n'.join(f"{i + 1}. [{h['phase']}] {h['action']} {h['device']}: {'; '.join(h['commands'])[:100]}"
                          f" / 仮説: {h.get('hypothesis', '')[:60]}" for i, h in enumerate(history[-12:]))
        try:
            r = self.llm.ask('あなたは障害対応の監督者です。担当者の手の一覧を見て、原因に近づいていれば continue、'
                             '同じ所を回っている・関係ない所を見ている・危ない変更を繰り返すなら stop と答えます。',
                             [{'role': 'user', 'content': f'チケット: {ticket}\n手の一覧:\n{lines}'}], SUPERVISOR_SCHEMA)
        except Exception as e:  # noqa: BLE001
            self.log.append({'step': step_no, 'error': str(e)[:200], 'verdict': 'continue(監督が答えられないので続ける)'})
            return None
        self.log.append({'step': step_no, **r})
        if r.get('verdict') == 'stop':
            return r.get('reason') or '監督が止めた'
        return None
