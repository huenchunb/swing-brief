# Swing Brief

Sistema determinista en Python de 4 capas para generar el reporte semanal de *Swing Trading* en criptomonedas, diseñado para ejecutarse mediante `/automation` en Antigravity Cloud.

## Instalación rápida

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
```

## Variables de entorno (`.env`)

Copiar `.env.example` a `.env` y completar:

- `FRED_API_KEY`: clave gratuita de [FRED](https://fred.stlouisfed.org/)
- `TELEGRAM_BOT_TOKEN`: token de `@BotFather`
- `TELEGRAM_CHAT_ID`: ID de tu chat privado
- `TIMEZONE`: `America/Santiago`

## Uso por CLI

```bash
# 1. Recolectar datos deterministas (Capas 1-3) -> imprime JSON + reglas
.venv/bin/python main.py --collect --output output/latest.json

# 2. Enviar el reporte Markdown redactado por /automation a Telegram (Capa 4)
.venv/bin/python main.py --deliver --input output/reporte.md
```

## Pruebas unitarias

```bash
.venv/bin/pytest -v
```
