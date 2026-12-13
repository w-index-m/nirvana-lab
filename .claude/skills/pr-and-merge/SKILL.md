---
name: pr-and-merge
description: このリポジトリ(w-index-m/nirvana-lab)で作業ブランチから main への PR を作り、CI を見届けて、頼まれたときだけマージする手順。「PR を作って」「main に入れて」「マージして」と言われたとき、PR の CI の通知が届いたときは必ずこのスキルを使う。
---

# PR とマージ

## 1. PR を作る

- `gh pr create` は使えない(GraphQL が断られる)。REST の `gh api` を使う。
- 本文はファイルに書いてから渡す。中身: 概要(コミットのまとめ)・確認したこと(全体テストの件数・ライブ検証)・確かめていないこと。末尾に会話で指定された PR 用のフッターを付ける。
- `.github/pull_request_template.md` があれば見出しをそろえる。

```bash
gh api repos/w-index-m/nirvana-lab/pulls -X POST -f title="..." \
  -f head=<作業ブランチ> -f base=main -F body=@<本文のファイル> --jq '.number, .html_url'
```

PR を作ったら `subscribe_pr_activity` で CI の通知を受けるようにする。

## 2. CI を見る

- 通知(check_suite.completed)は古いコミットの分が先に届くことがある。必ず今の head を確かめる:

```bash
gh api repos/w-index-m/nirvana-lab/pulls/<番号> --jq '[.state,.mergeable_state,.head.sha] | @tsv'
gh api repos/w-index-m/nirvana-lab/commits/<head の sha>/check-runs --jq '.check_runs[] | [.name,.status,.conclusion] | @tsv'
```

- pytest と scenario-regression が全部 success になるまで待つ。待つ間はポーリングしない(通知が来る)。
- 赤なら原因を直して push する。テストを消す・スキップする・再実行を繰り返すことで緑にしない。

## 3. マージ(頼まれたときだけ)

- CI が緑でも、利用者が「マージして」と言っていなければマージしない。言われていれば、緑になったのを確かめてからマージする:

```bash
gh api repos/w-index-m/nirvana-lab/pulls/<番号>/merge -X PUT -f merge_method=merge -f sha=<head の sha> --jq '[.merged,.sha] | @tsv'
```

- マージ後は `unsubscribe_pr_activity`。続けて同じブランチで作業するときは `git fetch origin main && git merge --ff-only origin/main` で最新にそろえる。
- 履歴は書き換えない(強制 push・rebase しない)。

## 4. 報告

PR のリンク(完全な URL のマークダウンリンク)、CI の結果、マージしたかどうか(マージコミット)を伝える。
