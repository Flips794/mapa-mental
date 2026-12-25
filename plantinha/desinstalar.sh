#!/usr/bin/env bash
# Remove a inicialização automática e o atalho do menu. Seus dados (pasta dados/) são mantidos.
PASTA="$(cd "$(dirname "$0")" && pwd)"
pkill -f "$PASTA/plantinha.py" 2>/dev/null || true
python3 "$PASTA/plantinha.py" --desinstalar
echo "Seus registros continuam guardados em: $PASTA/dados"
