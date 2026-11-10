# Mi servidor

- **App web** (`app.py`): se publica en Render y se actualiza sola con cada cambio en GitHub.
- **Tarea automática** (`automatizaciones/tarea.py`): GitHub Actions la ejecuta todos los días a las 8:00 UTC.
  Cambia la hora en `.github/workflows/tarea-automatica.yml` (formato cron) o ejecútala a mano en la pestaña **Actions**.

## Probar en tu PC

```
pip install -r requirements.txt
python app.py
```
y abre http://localhost:5000

## Nota sobre Render gratis
Si nadie visita la app durante ~15 minutos se duerme; la siguiente visita tarda unos segundos en despertarla.
