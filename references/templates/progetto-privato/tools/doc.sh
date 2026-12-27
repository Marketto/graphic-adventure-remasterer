#!/bin/sh
# doc.sh <file.md> [titolo] [--tutte]: legge un documento grande a sezioni, in un comando solo.
#   sh tools/doc.sh docs/test.md                 indice: riga, livello e titolo di ogni sezione (## e più)
#   sh tools/doc.sh docs/test.md "regress"       la prima sezione col titolo che contiene il testo (regex, senza
#                                                distinzione di maiuscole), con le sottosezioni, fino alla prossima
#                                                sezione dello stesso livello o superiore; righe numerate
#   ... --tutte                                  tutte le sezioni che corrispondono, non solo la prima
# I blocchi di codice (```) non contano come titoli.
[ $# -ge 1 ] && [ -f "$1" ] || { sed -n 2,7p "$0"; exit 1; }
F=$1; T=${2:-}; TUTTE=0
[ "${3:-}" = --tutte ] && TUTTE=1
if [ -z "$T" ]; then
  awk '/^```/{c=!c} !c && /^##+ /{n=match($0,/ /); printf "%5d %s\n", NR, substr("            ",1,(n-3)*2) substr($0,n+1)}' "$F"
  exit 0
fi
awk -v t="$T" -v tutte=$TUTTE '
  BEGIN { t = tolower(t) }
  /^```/ { c = !c }
  {
    lv = 0
    if (!c && /^#+ /) lv = match($0, / /) - 1
    if (dentro && lv && lv <= liv) { dentro = 0; if (!tutte) exit }
    if (!dentro && lv && tolower($0) ~ t) { dentro = 1; liv = lv; trovate++ }
    if (dentro) printf "%5d  %s\n", NR, $0
  }
  END { if (!trovate) { print "nessuna sezione con /" t "/" > "/dev/stderr"; exit 1 } }' "$F"
