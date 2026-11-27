"""Builds the deterministic JSON payload + strict analysis rules for Antigravity /automation."""

from src.schemas import AutomationPayload, SwingBriefData

ANALYSIS_RULES: dict[str, object] = {
    "role": "Analista cuantitativo senior de Swing Trading en criptomonedas",
    "language": "es",
    "output_format": "Markdown limpio compatible con Telegram",
    "strict_constraints": [
        "PROHIBIDO inventar, estimar o interpolar cifras que no estén presentes en `data`.",
        "Cita exactamente los números del JSON (precios, EMA 20/50, RSI semanal, ATR 14, distancias %, flujos ETF, tasas FRED y unlocks).",
        "Clasifica obligatoriamente cada activo de la watchlist en exactamente una categoría: `Favorable`, `Neutral`, o `Evitar (Riesgo Macro/Unlock)`.",
        "Si cualquier fuente o campo viene como `N/A` o figura en `source_health.degraded_sources`, adviértelo explícitamente en el reporte.",
        "No recalcules indicadores técnicos; usa exclusivamente los valores ya calculados en `data.assets[*].technical`.",
    ],
    "allowed_classifications": [
        "Favorable",
        "Neutral",
        "Evitar (Riesgo Macro/Unlock)",
    ],
}


def build_automation_payload(data: SwingBriefData) -> AutomationPayload:
    """Wrap SwingBriefData with the strict analysis rules contract for /automation."""
    return AutomationPayload(
        analysis_rules=ANALYSIS_RULES,
        data=data,
    )
