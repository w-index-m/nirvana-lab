#!/usr/bin/env bash
# PreToolUse(Bash) フック: git commit の前に、コミットに入りそうな差分に秘密が無いかを見る。
# 見つかったら exit 2 でコマンドを止める(値は表示しない。ファイル名と種類だけ)。
# 誤検知の行は、その行に "nosecret" と書けば除外される。
set -u
cmd=$(jq -r '.tool_input.command // ""' 2>/dev/null)
case "$cmd" in *"git commit"*|*"git"*"commit "*) ;; *) exit 0 ;; esac
root=$(git rev-parse --show-toplevel 2>/dev/null) || exit 0
cd "$root" || exit 0

# 1) ファイル名で止めるもの
bad_names=$( { git diff --cached --name-only --diff-filter=AM; git diff --name-only --diff-filter=AM;
               git ls-files --others --exclude-standard; } 2>/dev/null | sort -u |
  grep -E '(^|/)(\.env(\..*)?|nirvana\.env|[^/]*\.(pem|key|p12|pfx|crt))$|(^|/)extra-ca/' )

# 2) 追加される行の中身で止めるもの(staged・未 staged・新規ファイル)
added=$( { git diff --cached -U0 --diff-filter=AM; git diff -U0 --diff-filter=AM;
           git ls-files --others --exclude-standard -z | xargs -0 -r grep -IHn '' 2>/dev/null | sed 's/^/+/'; } 2>/dev/null |
  grep -E '^\+' | grep -v '^+++' | grep -v 'nosecret' )
declare -A pats=(
  ['秘密鍵']='-----BEGIN ([A-Z]+ )?PRIVATE KEY-----'
  ['AWS アクセスキー']='AKIA[0-9A-Z]{16}'
  ['GitHub トークン']='(gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{50,})'
  ['Groq キー']='gsk_[A-Za-z0-9]{40,}'
  ['Anthropic キー']='sk-ant-[A-Za-z0-9_-]{30,}'
  ['OpenAI キー']='sk-(proj-)?[A-Za-z0-9_-]{40,}'
  ['Slack トークン']='xox[baprs]-[A-Za-z0-9-]{20,}'
  ['Google API キー']='AIza[0-9A-Za-z_-]{35}'
)
hits=""
for k in "${!pats[@]}"; do
  if printf '%s\n' "$added" | grep -Eq -- "${pats[$k]}"; then hits+="  - 中身: $k"$'\n'; fi
done
if [ -n "$bad_names" ]; then
  while IFS= read -r f; do hits+="  - ファイル: $f(鍵・証明書・.env の類)"$'\n'; done <<< "$bad_names"
fi
[ -z "$hits" ] && exit 0
{
  echo "コミットを止めました: 秘密らしきものがコミットに入りそうです(値は表示しません)。"
  printf '%s' "$hits"
  echo "外すか .gitignore に入れてください。誤検知の行は、その行に nosecret と書くと除外されます。"
} >&2
exit 2
