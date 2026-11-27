"""
harness/validation.py
Validazione degli argomenti dei tool prima della loro esecuzione.

Controlla, sulla base dello schema JSON esposto dal server MCP, che i parametri
obbligatori siano presenti e contengano valori reali (non segnaposto come 'null').
I parametri opzionali con un segnaposto vengono semplicemente scartati.
"""

from typing import Any, Dict, List, Tuple

# Valori che i modelli piccoli usano al posto di "nessun valore"
PLACEHOLDER_VALUES = {"", "null", "none", "n/a", "na", "nil", "undefined"}


def _is_placeholder(value: Any) -> bool:
    if value is None:
        return True
    return isinstance(value, str) and value.strip().lower() in PLACEHOLDER_VALUES


def _has_wrong_type(expected: str, value: Any) -> bool:
    if expected in ("integer", "number"):
        if isinstance(value, bool):
            return True
        if isinstance(value, (int, float)):
            return False
        try:
            float(str(value))
            return False
        except ValueError:
            return True
    return False


def validate_tool_arguments(schema: Dict[str, Any], args: Dict[str, Any]) -> Tuple[Dict[str, Any], List[str]]:
    """
    Restituisce (argomenti_puliti, problemi).
    Se 'problemi' non e' vuota, il tool non deve essere eseguito.
    """
    properties = schema.get("properties", {}) or {}
    required = schema.get("required", []) or []

    problems: List[str] = []
    cleaned: Dict[str, Any] = {}

    for name, value in args.items():
        if _is_placeholder(value):
            if name in required:
                problems.append(f"il parametro obbligatorio '{name}' non ha un valore reale (ricevuto {value!r})")
            continue  # parametro opzionale vuoto: scartato
        expected = properties.get(name, {}).get("type")
        if expected and _has_wrong_type(expected, value):
            problems.append(f"il parametro '{name}' deve essere di tipo {expected} (ricevuto {value!r})")
        cleaned[name] = value

    for name in required:
        if name not in args:
            problems.append(f"manca il parametro obbligatorio '{name}'")

    return cleaned, problems