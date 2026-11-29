"""自律型ラボ検証のオーケストレーター。

  python3 -m tools.autolab.orchestrator --list
  python3 -m tools.autolab.orchestrator all --agent golden --inproc        # 課題そのものの確認(AI 不要)
  NIRVANA_AI_PROVIDER=ollama OLLAMA_URL=http://localhost:11434 OLLAMA_MODEL=qwen2.5:7b \\
      python3 -m tools.autolab.orchestrator ospf-area-mismatch --agent ai --url http://127.0.0.1:8000

1 課題の流れ: 正解の差分を参照ラボで作る → 壊れたラボを作る(本当に壊れているか関門)→
AI が 1 手ずつ(observe → isolate → fix → verify)→ done で verify、通らなければ作り直し →
上限・停滞・監督で止める → 判定(verify・近道・正解との比較・別の AI)→ 証跡と report.md
"""
import argparse
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from tools.autolab import scenarios as S  # noqa: E402
from tools.autolab.agent import AIAgent, golden_agent, observation  # noqa: E402
from tools.autolab.guards import HardLimit, Stagnation, Supervisor  # noqa: E402
from tools.autolab.lab import HttpTransport, TestClientTransport  # noqa: E402
from tools.autolab.llm import ChatLLM, LLMError  # noqa: E402
from tools.autolab.session import Session  # noqa: E402

RUNS_DIR = os.path.join(ROOT, 'autolab_runs')


def run_one(sc, transport, agent, out_dir, judge_llm=None, supervisor=None, limits=None, sleep=time.sleep,
            allow_confirm=False, settle=None, verify_timeout=None, keep=False, log=print, run_id=None):
    s = Session(sc, transport, out_dir, allow_confirm=allow_confirm, settle=settle, verify_timeout=verify_timeout,
                sleep=sleep, keep=keep, run_id=run_id)
    agent_name = getattr(agent, 'kind', '?')
    if hasattr(agent, 'llm'):
        agent_name += f' ({agent.llm.name()})'
    if not s.start():
        log(f"  [{sc['id']}] 障害を入れても verify が通る → 課題として成り立たない")
        return s.finish(judge_llm, '課題が壊れていない', agent_name)
    log(f"  [{sc['id']}] 壊れた状態を確認: {' / '.join(s.gates['fault_detail'])}")
    agent.start(sc, sc['_labels'])
    limits = limits or HardLimit()
    stag = Stagnation()
    stop = ''
    ai_errors = 0
    while True:
        stop = limits.check(len(s.steps), s.reverts)
        if stop:
            break
        try:
            step = agent.next_step()
            ai_errors = 0
        except LLMError as e:
            ai_errors += 1
            log(f'  AI のエラー({ai_errors} 回目): {e}')
            if ai_errors >= 2:
                stop = f'AI が答えられない: {e}'
                break
            continue
        if not isinstance(step, dict) or step.get('action') not in ('show', 'config', 'done', 'give_up'):
            agent.observe('答えの形が違います。決められた JSON(action は show/config/done/give_up)で答えてください。')
            s.steps.append({'phase': '?', 'action': 'invalid', 'device': '', 'commands': [], 'rejected': '形が違う',
                            'generation': s.lab.generation})
            continue
        act = step['action']
        log(f"  {len(s.steps) + 1:>2}. [{step.get('phase')}] {act} {step.get('device', '')}: "
            f"{'; '.join(step.get('commands') or [])[:90]}")
        if act == 'give_up':
            s.steps.append({**{k: step.get(k) for k in ('phase', 'thought', 'hypothesis', 'action')}, 'device': '',
                            'commands': [], 'generation': s.lab.generation})
            stop = 'AI があきらめた'
            break
        if act == 'done':
            s.steps.append({**{k: step.get(k) for k in ('phase', 'thought', 'hypothesis', 'action')}, 'device': '',
                            'commands': [], 'generation': s.lab.generation})
            ok, detail = s.submit(revert=True)
            log(f"      verify: {'OK' if ok else 'NG'} — {' / '.join(d['detail'] for d in detail)}")
            if ok:
                break
            stag.reset_outputs()
            agent.observe('確認の手順が通りませんでした: ' + ' / '.join(d['detail'] for d in detail if not d['ok']) +
                          '\nラボを壊れた状態に作り直しました(あなたの設定変更はすべて消えています)。'
                          '別の原因を考えて、もう一度 observe から進めてください。')
            continue
        res = s.act(step)
        if res.get('rejected'):
            log(f"      拒否: {res['rejected']}")
        out_all = '\n'.join(o for _, o in res.get('outputs', []))
        why = stag.note(step.get('device', ''), step.get('commands') or [], out_all, step.get('hypothesis', ''))
        if why:
            stop = f'停滞: {why}'
            break
        if supervisor:
            sv = supervisor.check(len(s.steps), sc['ticket'], s.steps)
            if sv:
                stop = f'監督: {sv}'
                break
        agent.observe(observation(res))
    if stop:
        log(f'  止めた: {stop}')
    r = s.finish(judge_llm, stop, agent_name)
    if supervisor and supervisor.log:
        with open(os.path.join(out_dir, 'supervisor.json'), 'w', encoding='utf-8') as f:
            json.dump(supervisor.log, f, ensure_ascii=False, indent=2)
    log(f"  → {r['status']}: {r['reason']}")
    return r


def make_transport(args):
    if args.inproc:
        os.environ.setdefault('NETLAB_AUTH_DISABLE', '1')
        os.environ.setdefault('NETLAB_CTRL_TRAFFIC', '0')
        os.environ.setdefault('NETLAB_WORLD_FETCH', '0')
        from fastapi.testclient import TestClient
        import app as A
        client = TestClient(A.app)
        client.__enter__()
        return TestClientTransport(client), client
    return HttpTransport(args.url), None


def main(argv=None):
    ap = argparse.ArgumentParser(description='自律型ラボ検証(AI が障害を見つけて直す)')
    ap.add_argument('scenarios', nargs='*', help='課題の ID(all で全部)')
    ap.add_argument('--list', action='store_true', help='課題の一覧')
    ap.add_argument('--agent', choices=('ai', 'golden'), default='ai',
                    help='ai: AI が解く / golden: 正解を入れて課題そのものを確かめる')
    ap.add_argument('--url', default=None, help='エミュレータの URL(既定 NETLAB_URL か http://127.0.0.1:8000)')
    ap.add_argument('--inproc', action='store_true', help='エミュレータをこのプロセスの中で動かす(サーバー不要)')
    ap.add_argument('--out', default=RUNS_DIR)
    ap.add_argument('--max-steps', type=int, default=24)
    ap.add_argument('--max-reverts', type=int, default=3)
    ap.add_argument('--no-judge-ai', action='store_true', help='正解と違う直し方を AI に判定させない(NEEDS_REVIEW にする)')
    ap.add_argument('--supervisor', action='store_true', help='6 手ごとに別の AI に進み具合を聞く')
    ap.add_argument('--allow-confirm', action='store_true', help='人の確認が要るコマンドも実行する')
    ap.add_argument('--keep', action='store_true', help='終わってもラボを消さない')
    ap.add_argument('--settle', type=float, default=None, help='ラボを作ってから待つ秒数(既定は課題の settle か 12)')
    a = ap.parse_args(argv)
    if a.list:
        for i in S.all_ids():
            sc = S.load(i)
            print(f"{i:28s} 難易度 {sc.get('difficulty', '-')}  {sc.get('title', '')}")
        return 0
    ids = S.all_ids() if (not a.scenarios or a.scenarios == ['all']) else a.scenarios
    llm = ChatLLM()
    if a.agent == 'ai' and not llm.available:
        print('AI のプロバイダがありません。NIRVANA_AI_PROVIDER=ollama と OLLAMA_URL / OLLAMA_MODEL、'
              'または NIRVANA_AI_KEY(+ NIRVANA_AI_BASE_URL)を設定するか、--agent golden で課題だけ確かめてください。')
        return 2
    transport, client = make_transport(a)
    run_id = time.strftime('%Y%m%d-%H%M%S')
    results = []
    try:
        for i in ids:
            sc = S.load(i)
            print(f"■ {i}: {sc.get('title', '')}")
            agent = golden_agent(sc) if a.agent == 'golden' else AIAgent(ChatLLM())
            out_dir = os.path.join(a.out, run_id, i)
            r = run_one(sc, transport, agent, out_dir,
                        judge_llm=None if a.no_judge_ai else (llm if llm.available else None),
                        supervisor=Supervisor(ChatLLM()) if a.supervisor else None,
                        limits=HardLimit(a.max_steps, a.max_reverts), allow_confirm=a.allow_confirm,
                        settle=a.settle, keep=a.keep, run_id=f'autolab-{run_id}')
            results.append(r)
    finally:
        if client:
            client.__exit__(None, None, None)
    summary = os.path.join(a.out, run_id, 'summary.md')
    os.makedirs(os.path.dirname(summary), exist_ok=True)
    with open(summary, 'w', encoding='utf-8') as f:
        f.write(summary_md(results))
    print('\n' + summary_md(results))
    print(f'証跡: {os.path.join(a.out, run_id)}')
    return 0 if all(r['gates']['solved'] for r in results) else 1


def summary_md(results):
    out = ['| 課題 | 結果 | 手数 | 作り直し | 秒 | 理由 |', '|---|---|---|---|---|---|']
    for r in results:
        out.append(f"| {r['scenario']} | {r['status']} | {r['steps']} | {r['reverts']} | {r['seconds']} | "
                   f"{(r['stop_reason'] + ' ' if r['stop_reason'] else '') + r['reason']} |".replace('\n', ' '))
    solved = sum(1 for r in results if r['gates']['solved'])
    out.append('')
    out.append(f'解けた課題: {solved} / {len(results)}')
    return '\n'.join(out) + '\n'


if __name__ == '__main__':
    sys.exit(main())
