"""
harness/llm_client.py
Livello di astrazione per il modello linguistico (LLM).

L'harness dipende solo da BaseLLMClient e dai tipi di llm_types.py.
Per supportare un nuovo fornitore basta scrivere una nuova sottoclasse
e registrarla in create_llm_client(): il ciclo agentico non cambia.

Formato neutro dei messaggi usato dall'harness:
  {"role": "system" | "user", "content": str}
  {"role": "assistant", "content": str, "tool_calls": [{"id", "name", "arguments"}]}
  {"role": "tool", "tool_call_id": str, "name": str, "content": str}

Formato neutro di un tool:
  {"name": str, "description": str, "parameters": <JSON Schema>}
"""

import os
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

from openai import OpenAI
from dotenv import load_dotenv

from harness.llm_types import LLMResponse, ToolCall, TokenUsage

load_dotenv()


class BaseLLMClient(ABC):
    """Interfaccia che ogni fornitore di modelli deve implementare."""

    provider: str
    model: str

    @abstractmethod
    def chat(
        self,
        messages: List[Dict[str, Any]],
        tools: Optional[List[Dict[str, Any]]] = None
    ) -> LLMResponse:
        """Invia la conversazione al modello e restituisce una risposta neutra."""


class OpenAICompatibleClient(BaseLLMClient):
    """Client per le API compatibili con OpenAI (OpenAI stesso e Ollama via /v1)."""

    def __init__(self, provider: str):
        self.provider = provider

        if provider == "ollama":
            base_url = os.getenv("OLLAMA_HOST", "http://localhost:11434") + "/v1"
            self.model = os.getenv("OLLAMA_MODEL", "llama3.2")
            # Ollama non richiede una vera chiave API, ma il client OpenAI la esige
            self.client = OpenAI(base_url=base_url, api_key="ollama")
        elif provider == "openai":
            self.model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
            self.client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        else:
            raise ValueError(f"Provider LLM '{provider}' non supportato.")

    # --- conversione dal formato neutro al formato OpenAI ---

    @staticmethod
    def _to_openai_messages(messages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        converted = []
        for m in messages:
            if m["role"] == "assistant" and m.get("tool_calls"):
                converted.append({
                    "role": "assistant",
                    "content": m.get("content") or "",
                    "tool_calls": [
                        {
                            "id": tc["id"],
                            "type": "function",
                            "function": {"name": tc["name"], "arguments": tc["arguments"]}
                        }
                        for tc in m["tool_calls"]
                    ]
                })
            else:
                converted.append(m)
        return converted

    @staticmethod
    def _to_openai_tools(tools: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        return [{"type": "function", "function": t} for t in tools]

    def chat(
        self,
        messages: List[Dict[str, Any]],
        tools: Optional[List[Dict[str, Any]]] = None
    ) -> LLMResponse:
        kwargs = {
            "model": self.model,
            "messages": self._to_openai_messages(messages),
            "temperature": 0.1,  # Bassa temperatura per maggiore aderenza ai tool
        }
        if tools:
            kwargs["tools"] = self._to_openai_tools(tools)
            kwargs["tool_choice"] = "auto"

        response = self.client.chat.completions.create(**kwargs)

        # --- conversione dal formato OpenAI al formato neutro ---
        message = response.choices[0].message
        usage = response.usage
        return LLMResponse(
            content=message.content,
            tool_calls=[
                ToolCall(id=tc.id, name=tc.function.name, arguments=tc.function.arguments or "{}")
                for tc in (message.tool_calls or [])
            ],
            usage=TokenUsage(
                prompt_tokens=usage.prompt_tokens if usage else 0,
                completion_tokens=usage.completion_tokens if usage else 0,
                total_tokens=usage.total_tokens if usage else 0,
            ),
        )


def create_llm_client() -> BaseLLMClient:
    """Sceglie l'implementazione in base alla variabile LLM_PROVIDER del file .env."""
    provider = os.getenv("LLM_PROVIDER", "ollama").lower()
    if provider in ("ollama", "openai"):
        return OpenAICompatibleClient(provider)
    raise ValueError(f"Provider LLM '{provider}' non supportato.")