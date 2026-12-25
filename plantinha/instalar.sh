#!/usr/bin/env bash
# Instala a Plantinha de Estudos: verifica dependências, cria o atalho no menu,
# ativa a abertura automática ao ligar o computador e já abre o app.
set -e
PASTA="$(cd "$(dirname "$0")" && pwd)"
echo "🌱 Plantinha de Estudos — instalação"

if ! python3 -c "import gi; gi.require_version('Gtk','3.0'); gi.require_version('PangoCairo','1.0'); from gi.repository import Gtk, PangoCairo; import cairo" 2>/dev/null; then
    echo "Faltam bibliotecas do GTK para Python. Instalando (vai pedir sua senha)..."
    sudo apt-get install -y python3-gi python3-gi-cairo gir1.2-gtk-3.0 python3-cairo
fi

python3 "$PASTA/plantinha.py" --instalar
pkill -f "$PASTA/plantinha.py" 2>/dev/null || true
sleep 0.5
nohup python3 "$PASTA/plantinha.py" --fundo >/dev/null 2>&1 &
echo "✔ Pronto! A árvore já está na sua área de trabalho (canto inferior direito)."
echo "  Clique nela para registrar estudos. Botão direito abre o menu."
