---
name: full-test-and-push
description: このリポジトリ(nirvana-lab)で変更をコミット・push する前に、全体テスト(約 2,300 件・約 22 分)を正しく流して結果を見分ける手順。コードを変えたあと「push して」「コミットして」「全体テストを流して」と言われたとき、または自分で push しようとするときは、資料だけの変更でない限り必ずこのスキルを使う。
---

# 全体テストから push まで

このリポジトリは「push の前に全体テストを通す」決まりです。単体では通るのに全体でだけ落ちる失敗が何度も出ているので、変更したファイルのテストだけで済ませないでください。

## 1. 準備

- 作業ディレクトリの `saved_config.json` を退避するか消す(gitignore 対象の実行時ファイル)。テストの TestClient は起動時にこのファイルを読み込むので、前回の装置が混ざって無関係なテストが落ちる。
- エミュレータ(`uvicorn app:app`)や `iac/*/deploy.sh up` の監視スタックが動いていたら止める。本物の BGP/OSPF/SNMP のポートが取り合いになり、壊れていないのに `ports already in use` で落ちる。
- 速いチェックを先に: 変えたファイルに `ruff check <ファイル>`、関係するテストファイルだけ `python3.11 -m pytest tests/test_xxx.py -q -p no:cacheprovider`。

## 2. 全体テスト

```bash
python3.11 -m pytest tests/ -q -p no:cacheprovider > <scratchpad>/full.log 2>&1
```

約 22 分かかるので、裏で流して(run_in_background)、その間に別の作業をしてよい。終わったら:

```bash
grep -E "^FAILED|^ERROR| passed| failed" <scratchpad>/full.log
```

## 3. 失敗の見分け方

- 失敗は原因を直す。テストを消す・スキップする・無効にして緑にしない。
- まずその1件を単体で流す。単体で通って全体でだけ落ちるなら、テスト同士の干渉(保存設定・裏で動くループ・共有の状態)を疑う。
- よくある原因:
  - 新しいサービスや機能を足したのに、一覧を固定しているテストが古い(例: compose のサービス一覧、quickstart の止めるプロセス一覧)→ テストの期待値を新しい仕様に合わせる。
  - 同じファイルのコピー(単体版 `cyber-view-standalone/` と `engine/`・`static/` の同じ中身)がずれた → コピーし直す。
- 既知の不安定なテスト: CLAUDE.md の「Working conventions」節を見る。それ以外の失敗は実際の問題として扱う。

## 4. コミットと push

- 秘密(鍵・トークン・`extra-ca/` の証明書・`.env`)をコミットしない。`git status --short` で確かめる。
- `git commit` の前にフック(`.claude/hooks/check-secrets.sh`)が秘密を検査し、見つかれば止める。止まったらそのファイルを外すか .gitignore に入れる。フックを外して通さない。
- コミットメッセージの末尾には、会話で指定された帰属の行(Co-Authored-By など)を付ける。
- push は今の作業ブランチへ: `git push -u origin <ブランチ>`。通信エラーは間隔を空けて最大 4 回まで再試行。
- 拒否されたら強制 push しない。`git fetch origin <ブランチ> && git merge --no-edit FETCH_HEAD` してから push し直し、そのことを報告する。
- テストの結果(件数・失敗の有無)を報告に書く。
