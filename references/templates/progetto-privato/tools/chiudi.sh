#!/bin/bash
# chiudi.sh: commit, push e PR verso main in un comando (skill chiusura-lavoro).
#   tools/chiudi.sh -m "messaggio" [-t "titolo PR"] [-b corpo.md] [-r ramo] [--prova]
#   -m  messaggio del commit (serve se ci sono modifiche)
#   -t  titolo della PR (predefinito: il messaggio); -b file col corpo (predefinito: il messaggio)
#   -r  ramo da creare se si è su main (fix/…, feat/…, docs/…): su main non si committa mai
#   --prova  dice cosa farebbe senza cambiare niente
# Gli hook restano attivi, mai --no-verify. Le cancellazioni grandi le blocca lo hook pre-commit: se sono volute,
# dirlo all'utente e ripetere con ALLOW_DELETIONS=1. L'unione la fa l'utente.
# Ultima riga: FINE esito=… [pr=N].
set -u
fine() { echo "FINE esito=$1${2:+ pr=$2}"; exit "${3:-0}"; }
cd "$(git rev-parse --show-toplevel 2>/dev/null)" || { echo "non è un repository git"; fine errore "" 2; }
MSG=""; TITOLO=""; CORPO=""; NUOVO=""; PROVA=0
while [ $# -gt 0 ]; do
	case $1 in
	-m|-t|-b|-r)
		[ $# -ge 2 ] || { echo "manca il valore di $1"; fine errore "" 2; }
		case $1 in -m) MSG=$2 ;; -t) TITOLO=$2 ;; -b) CORPO=$2 ;; -r) NUOVO=$2 ;; esac
		shift ;;
	--prova) PROVA=1 ;;
	-h|--help) sed -n 2,11p "$0"; exit 0 ;;
	*) echo "opzione sconosciuta: $1"; fine errore "" 2 ;;
	esac
	shift
done
esegui() { if [ $PROVA = 1 ]; then echo "[prova] $*"; else "$@"; fi; }

[ -z "$CORPO" ] || [ -f "$CORPO" ] || { echo "corpo mancante: $CORPO"; fine errore "" 2; }
ramo=$(git rev-parse --abbrev-ref HEAD)
[ "$ramo" = HEAD ] && { echo "HEAD staccato: passa a un ramo"; fine errore "" 2; }
n=$(git status --porcelain | wc -l | tr -d ' ')
echo "ramo $ramo, $n file modificati o nuovi"
git status --porcelain | head -10 | sed 's/^/  /'
[ "$n" -gt 0 ] && [ -z "$MSG" ] && { echo "ci sono modifiche: serve -m \"messaggio\""; fine errore "" 2; }

if [ "$ramo" = main ] || [ "$ramo" = master ]; then
	[ -n "$NUOVO" ] || { echo "sei su $ramo: indica il ramo con -r fix/…|feat/…|docs/…"; fine errore "" 2; }
	esegui git switch -q -c "$NUOVO" || fine errore "" 1
	ramo=$NUOVO
fi
if [ "$n" -gt 0 ]; then
	esegui git add -A || fine errore "" 1
	esegui git commit -q -m "$MSG" || { echo "commit non riuscito (hook?)"; fine errore "" 1; }
fi

# oltre circa 50 MB il push può fallire con HTTP 413
base=origin/main; git rev-parse -q --verify "origin/$ramo" >/dev/null && base="origin/$ramo"
mb=$(git rev-list --objects "$base..HEAD" 2>/dev/null | git cat-file --batch-check='%(objecttype) %(objectsize)' |
	awk '$1=="blob"{s+=$2} END{printf "%d", s/1048576}')
[ "${mb:-0}" -ge 50 ] && echo "ATTENZIONE: ~$mb MB in un push, dividi in commit più piccoli"
esegui git push -q -u origin "$ramo" || { echo "push non riuscito"; fine errore "" 1; }
[ $PROVA = 1 ] && { echo "[prova] PR verso main: ${TITOLO:-$MSG}"; fine prova; }

pr=$(gh pr view "$ramo" --json number,state -q 'select(.state=="OPEN") | .number' 2>/dev/null)
if [ -z "$pr" ]; then
	titolo=${TITOLO:-${MSG%%$'\n'*}}
	[ -n "$titolo" ] || { echo "nessuna PR aperta e nessun titolo (-t o -m)"; fine errore "" 2; }
	if [ -n "$CORPO" ]; then set -- --body-file "$CORPO"; else set -- --body "${MSG:-$titolo}"; fi
	url=$(gh pr create --base main --head "$ramo" --title "$titolo" "$@") || { echo "PR non creata"; fine errore "" 1; }
	pr=${url##*/}; echo "PR aperta: $url"
fi
fine pronta "$pr"
