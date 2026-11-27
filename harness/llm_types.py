"""
harness/llm_types.py
Tipi neutri scambiati tra l'harness e qualsiasi modello linguistico.
Il ciclo agentico usa solo questi oggetti e non conosce il formato di nessun fornitore.
"""

from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class ToolCall:
    """Richiesta di esecuzione di un tool formulata dal modello."""
    id: str
    name: str
    arguments: str  # stringa JSON grezza, validata dall'harness


@dataclass
class TokenUsage:
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0


@dataclass
class LLMResponse:
    """Risposta neutra del modello: testo, eventuali tool richiesti e token consumati."""
    content: Optional[str] = None
    tool_calls: List[ToolCall] = field(default_factory=list)
    usage: TokenUsage = field(default_factory=TokenUsage)