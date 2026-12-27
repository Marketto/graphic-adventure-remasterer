#!/bin/sh
# Stato del progetto in un comando (per "riprendi" e "come va?"): ramo, modifiche, worktree, consegne, PR,
# release e voci aperte della roadmap. Non fa git fetch: usa i dati remoti già scaricati.
# Uso: sh tools/stato.sh
cd "$(dirname "$0")/.." || exit 1

echo "== Ramo: $(git rev-parse --abbrev-ref HEAD) ($(git log -1 --format='%h %ad' --date=format:'%d/%m %H:%M'))"
n=$(git status --porcelain | wc -l | tr -d ' ')
[ "$n" -gt 0 ] && { echo "   $n file modificati:"; git status --porcelain | head -8; }
git worktree list | sed -n '2,$p' | sed 's/^/   worktree: /'
ls -t .tmp/consegne/*.md 2>/dev/null | head -3 | sed 's/^/   consegne: /'

echo "== Ultime unioni su main"
git log origin/main --merges -4 --format='   %ad %s' --date=format:'%d/%m %H:%M' 2>/dev/null | cut -c1-110

if command -v gh >/dev/null 2>&1; then
  echo "== PR aperte"
  gh pr list --limit 10 --json number,title,headRefName \
    -q '.[] | "   #\(.number) \(.title) [\(.headRefName)]"' 2>/dev/null || echo "   (gh non risponde)"
  echo "== Release"
  gh release list -L 2 2>/dev/null | cut -f1-3 | sed 's/^/   /'
fi

if [ -f docs/roadmap.md ]; then
  echo "== Roadmap: voci aperte"
  grep -E '^\|' docs/roadmap.md | sed 1,2d | grep -v '✅' | cut -d'|' -f2-4 | head -15 | sed 's/^/  /'
fi
exit 0
