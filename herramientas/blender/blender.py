#!/usr/bin/env python3
"""Habla con Blender (complemento «MCP for Blender», puerto 9876) sin cliente MCP.

    python3 herramientas/blender/blender.py info
    python3 herramientas/blender/blender.py codigo 'import bpy; bpy.ops.mesh.primitive_cube_add()'
    python3 herramientas/blender/blender.py archivo script.py
Antes: bash herramientas/blender/arrancar.sh  (instala Blender si falta y lo deja abierto en segundo plano).
"""
import json
import socket
import sys


def pedir(tipo, params=None, host="127.0.0.1", puerto=9876):
    with socket.create_connection((host, puerto), timeout=600) as s:
        s.sendall(json.dumps({"type": tipo, "params": params or {}}).encode())
        datos = b""
        while True:
            trozo = s.recv(65536)
            if not trozo:
                break
            datos += trozo
            try:
                return json.loads(datos.decode())
            except ValueError:
                continue
    return json.loads(datos.decode())


if __name__ == "__main__":
    orden = sys.argv[1] if len(sys.argv) > 1 else "info"
    if orden == "info":
        r = pedir("get_scene_info")
    elif orden == "codigo":
        r = pedir("execute_code", {"code": sys.argv[2]})
    elif orden == "archivo":
        r = pedir("execute_code", {"code": open(sys.argv[2], encoding="utf-8").read()})
    else:
        sys.exit(__doc__)
    print(json.dumps(r, ensure_ascii=False, indent=1)[:4000])
