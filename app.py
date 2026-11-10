from datetime import datetime, timezone
from flask import Flask, jsonify

import despertador
import terminal

app = Flask(__name__)
terminal.init_app(app)
despertador.arrancar()
ARRANQUE = datetime.now(timezone.utc)


@app.route("/")
def inicio():
    return """<!doctype html>
<html lang="es"><head><meta charset="utf-8"><title>Mi servidor</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>body{font-family:system-ui;max-width:600px;margin:60px auto;padding:0 16px}</style></head>
<body><h1>✅ Mi app funciona</h1>
<p>Esta app está publicada en Render y se actualiza sola cada vez que cambias el código en GitHub.</p>
<p>Prueba también <a href="/estado">/estado</a> y <a href="/fuchi">/fuchi</a>.</p>
<p>🖥️ <a href="/terminal">Mi terminal Linux</a> (con contraseña).</p></body></html>"""


@app.route("/fuchi")
def fuchi():
    return app.send_static_file("fuchi.html")


@app.route("/estado")
def estado():
    ahora = datetime.now(timezone.utc)
    return jsonify(
        ok=True,
        hora_servidor=ahora.isoformat(),
        encendida_desde=ARRANQUE.isoformat(),
        segundos_encendida=int((ahora - ARRANQUE).total_seconds()),
    )


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
