"""1 つの課題を 1 回解く間の状態(オーケストレーターと MCP サーバーで共用)。

  s = Session(scenario, transport, out_dir)
  s.start()                   参照用ラボで正解の差分を作る → 壊れたラボを作る → 本当に壊れているか確かめる
  s.act(step)                 AI の 1 手(show/config)を仕分けて実行し、証跡を書く
  s.submit()                  verify。通らなければラボを壊れた状態に作り直す(revert)
  s.finish(judge_llm)         最終判定・report.md を書いて片付ける
"""
import json
import os
import time

from . import judge as J
from .classifier import classify
from .lab import Lab


class Session:
    def __init__(self, scenario, transport, out_dir, allow_confirm=False, settle=None, verify_timeout=None,
                 sleep=time.sleep, keep=False, run_id=None):
        self.sc = scenario
        self.t = transport
        self.out = out_dir
        self.allow_confirm = allow_confirm
        self.settle = scenario.get('settle', 12) if settle is None else settle
        self.verify_timeout = scenario.get('verify_timeout', 45) if verify_timeout is None else verify_timeout
        self.sleep = sleep
        self.keep = keep
        self.lab = Lab(scenario, transport, run_id=run_id)
        self.steps = []
        self.reverts = 0
        self.gen_lines = {}          # 今の作り直し以降に AI が入れた設定行
        self.gates = {}
        self.verify_detail = []
        self.solved_verify = False
        self.n_evidence = 0
        self.t0 = time.time()
        os.makedirs(out_dir, exist_ok=True)

    # ── 始める ──
    def start(self):
        sc = self.sc
        self.lab.event('start', name=sc['id'])
        ref = Lab(sc, self.t, activity=False)
        ref.build(inject=True)
        broken = ref.snapshot()
        for lb, lines in (sc.get('golden') or {}).items():
            ref.config(lb, lines, record=False)
        self.golden_delta = J.delta(broken, ref.snapshot())
        ref.teardown()
        self.gates['golden_changes_config'] = bool(self.golden_delta)

        self.lab.build(inject=True)
        self.sleep(self.settle)
        self.broken = self.lab.snapshot()
        ok, detail = J.verify(self.lab, sc['verify'], timeout=0, sleep=self.sleep)
        self.gates['fault_reproduced'] = not ok          # 壊れていなければ課題にならない
        self.gates['fault_detail'] = [d['detail'] for d in detail]
        return self.gates['fault_reproduced']

    # ── 1 手 ──
    def act(self, step):
        """step: agent.STEP_SCHEMA の形。戻り値 {device, outputs:[(cmd, out)], rejected?, note?}"""
        action = step.get('action')
        dev = step.get('device', '')
        cmds = [c for c in (step.get('commands') or []) if str(c).strip()][:8]
        res = {'device': dev, 'outputs': []}
        if action not in ('show', 'config'):
            res['rejected'] = f'action は show か config({action})'
        elif dev not in self.lab.labels():
            res['rejected'] = f'装置 {dev!r} はありません(あるのは {", ".join(self.lab.labels())})'
        elif not cmds:
            res['rejected'] = 'コマンドがありません'
        else:
            for c in cmds:
                lv, why = classify(c, config=(action == 'config'))
                if lv == 'forbid' or (lv == 'confirm' and not self.allow_confirm):
                    res['rejected'] = f'{c!r} は{"実行しない" if lv == "forbid" else "人の確認が必要な"}コマンド({why})'
                    break
        if not res.get('rejected'):
            if action == 'show':
                for c in cmds:
                    res['outputs'].append((c, self.lab.cli(dev, c)))
            else:
                outs = self.lab.config(dev, cmds)
                res['outputs'] = list(zip(cmds, outs[1:-1]))
                self.gen_lines.setdefault(dev, []).extend(cmds)
                errs = [o.strip() for o in outs[1:-1] if o.strip().startswith('%')]
                if errs:
                    res['note'] = '設定のエラー: ' + ' / '.join(errs[:3])
        self.steps.append({**{k: step.get(k) for k in ('phase', 'thought', 'hypothesis', 'intent', 'action', 'device')},
                           'commands': cmds, 'rejected': res.get('rejected'), 'generation': self.lab.generation,
                           't': round(time.time() - self.t0, 1)})
        self._evidence(step, res)
        return res

    def _evidence(self, step, res):
        self.n_evidence += 1
        it = step.get('intent') or {}
        lines = [f"# evidence {self.n_evidence:03d}  scenario={self.sc['id']}  step={len(self.steps)}  "
                 f"generation={self.lab.generation}  phase={step.get('phase')}  action={step.get('action')}",
                 f"# Intent Given    : {it.get('given', '')}",
                 f"# Intent Target   : {it.get('target', '')}",
                 f"# Intent Expected : {it.get('expected', '')}",
                 f"# Intent Purpose  : {it.get('purpose', '')}",
                 f"# Thought         : {step.get('thought', '')}",
                 f"# Hypothesis      : {step.get('hypothesis', '')}", '']
        if res.get('rejected'):
            lines.append(f"# REJECTED: {res['rejected']}")
            lines += [f'#   {c}' for c in step.get('commands') or []]
        for c, out in res.get('outputs', []):
            lines += [f"{res['device']}# {c}", out.rstrip(), '']
        if res.get('note'):
            lines.append(f"# NOTE: {res['note']}")
        with open(os.path.join(self.out, f'evidence_{self.n_evidence:03d}.txt'), 'w', encoding='utf-8') as f:
            f.write('\n'.join(lines) + '\n')

    # ── 直った? ──
    def submit(self, revert=True):
        """verify を通す。通らなければ(revert=True なら)ラボを壊れた状態に作り直す。戻り値 (ok, 説明)"""
        ok, detail = J.verify(self.lab, self.sc['verify'] + list(self.sc.get('verify_extra') or []),
                              timeout=self.verify_timeout, sleep=self.sleep)
        self.verify_detail = detail
        self.lab.event('pass' if ok else 'fail', name=f"{self.sc['id']} verify",
                       detail='; '.join(d['detail'] for d in detail)[:300])
        if ok:
            self.solved_verify = True
            return True, detail
        if revert:
            self.revert()
        return False, detail

    def revert(self):
        """装置を消して、壊れた状態から作り直す(Clean Delta Revert をエミュレータでは作り直しで行う)"""
        self.reverts += 1
        self.lab.rebuild()
        self.gen_lines = {}
        self.sleep(self.settle)

    # ── 終わり ──
    def finish(self, judge_llm=None, stop_reason='', agent_name=''):
        after = self.lab.snapshot() if self.lab.ids else {}
        agent_delta = J.delta(self.broken, after) if after else {}
        added = {lb: v['added'] for lb, v in agent_delta.items()}
        lines = {lb: list(self.gen_lines.get(lb, [])) + added.get(lb, []) for lb in set(self.gen_lines) | set(added)}
        forb = J.forbidden_hits(self.sc, lines)
        if self.solved_verify and not forb and self.gates.get('fault_reproduced'):
            # 確認した後に近道の設定を足していないかも見るため、最後にもう一度だけ短く確かめる
            ok, _ = J.verify(self.lab, self.sc['verify'], timeout=min(10, self.verify_timeout), sleep=self.sleep)
            self.solved_verify = ok
        if not self.gates.get('fault_reproduced'):
            verdict = {'status': 'INVALID_SCENARIO', 'reason': '障害を入れても verify が通ってしまう(課題として成り立たない)'}
        else:
            verdict = J.judge(self.sc, self.solved_verify, self.golden_delta, agent_delta, forb, judge_llm)
        result = {
            'scenario': self.sc['id'], 'title': self.sc.get('title', ''), 'agent': agent_name,
            'status': verdict['status'], 'reason': verdict['reason'], 'stop_reason': stop_reason,
            'steps': len(self.steps), 'reverts': self.reverts, 'seconds': round(time.time() - self.t0, 1),
            'verify': self.verify_detail, 'golden_delta': self.golden_delta, 'agent_delta': agent_delta,
            'forbidden': forb,
        }
        self.gates.update({'solved': verdict['status'].startswith('SOLVED'), 'forbidden_used': bool(forb),
                           'verify_passed': self.solved_verify})
        self._write(result)
        self.lab.event('pass' if result['gates']['solved'] else 'fail', name=self.sc['id'],
                       detail=f"{verdict['status']}: {verdict['reason']}"[:300])
        self.lab.event('end', name=self.sc['id'])
        if not self.keep:
            self.lab.teardown()
        return result

    def _write(self, result):
        result['gates'] = self.gates
        j = lambda name, obj: open(os.path.join(self.out, name), 'w', encoding='utf-8').write(  # noqa: E731
            json.dumps(obj, ensure_ascii=False, indent=2, default=list))
        j('index.json', self.steps)
        j('gates.json', self.gates)
        j('result.json', result)
        with open(os.path.join(self.out, 'report.md'), 'w', encoding='utf-8') as f:
            f.write(report_md(self.sc, result, self.steps))


def report_md(sc, r, steps):
    out = [f"# {sc['id']}: {sc.get('title', '')}", '',
           f"- 結果: **{r['status']}** — {r['reason']}",
           f"- エージェント: {r['agent']} / 手数 {r['steps']} / 作り直し {r['reverts']} 回 / {r['seconds']} 秒"]
    if r.get('stop_reason'):
        out.append(f"- 止めた理由: {r['stop_reason']}")
    out += ['', '## チケット', '', sc['ticket'].strip(), '', '## 関門', '']
    for k, v in r['gates'].items():
        if k != 'fault_detail':
            out.append(f'- {k}: {v}')
    out += ['', '## 手', '', '| # | 段階 | 装置 | 操作 | コマンド | 仮説 |', '|---|---|---|---|---|---|']
    for i, s in enumerate(steps, 1):
        cmd = '; '.join(s['commands'])[:80].replace('|', '\\|')
        act = s['action'] + (' (拒否)' if s.get('rejected') else '')
        out.append(f"| {i} | {s.get('phase')} | {s.get('device')} | {act} | {cmd} | {(s.get('hypothesis') or '')[:50]} |")
    out += ['', '## 設定の差分(壊れた状態から)', '']
    for title, d in (('正解', r['golden_delta']), ('AI', r['agent_delta'])):
        out.append(f'**{title}**')
        out.append('')
        if not d:
            out.append('- (変更なし)')
        for lb, v in d.items():
            out += [f'- {lb}: +`{x.strip()}`' for x in v['added']] + [f'- {lb}: -`{x.strip()}`' for x in v['removed']]
        out.append('')
    out += ['## 確認(verify)', ''] + [f"- {'OK' if v['ok'] else 'NG'}: {v['detail']}" for v in r['verify']]
    return '\n'.join(out) + '\n'
