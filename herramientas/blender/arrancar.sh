#!/usr/bin/env bash
# Deja Blender abierto (sin pantalla, con xvfb) y el complemento «MCP for Blender» escuchando en el puerto 9876.
# Instala Blender y lo que falte la primera vez (apt; ~1 GB). Uso: bash herramientas/blender/arrancar.sh
set -e
AQUI="$(cd "$(dirname "$0")" && pwd)"
if (echo > /dev/tcp/127.0.0.1/9876) 2>/dev/null; then echo "Blender ya está listo (puerto 9876)."; exit 0; fi
if ! command -v blender >/dev/null; then
  apt-get update -qq >/dev/null 2>&1 || true
  DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends blender python3-requests xvfb >/dev/null
fi
nohup xvfb-run -a blender --factory-startup --python-expr \
  "import sys; sys.path.insert(0, '$AQUI'); import addon; addon.register()" > /tmp/blender_mcp.log 2>&1 &
for i in $(seq 1 45); do
  if (echo > /dev/tcp/127.0.0.1/9876) 2>/dev/null; then echo "Blender listo (puerto 9876)."; exit 0; fi
  sleep 2
done
echo "Blender no arrancó: mira /tmp/blender_mcp.log"; exit 1
