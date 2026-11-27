"""
harness/logger.py
Modulo di logging strutturato in formato JSONL per l'harness agentico.
"""

import os
import json
import uuid
from datetime import datetime, timezone

class AgentLogger:
    def __init__(self, log_dir: str = "logs", log_filename: str = "agent_execution.jsonl"):
        self.log_dir = log_dir
        os.makedirs(self.log_dir, exist_ok=True)
        self.log_path = os.path.join(self.log_dir, log_filename)
        self.run_id = None

    def start_run(self) -> str:
        """Genera un identificativo che raggruppa tutti i passi di una stessa richiesta."""
        self.run_id = uuid.uuid4().hex[:8]
        return self.run_id

    def log_step(self, step_data: dict):
        """Salva un evento strutturato nel file JSONL."""
        log_entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "run_id": self.run_id,
            **step_data
        }
        with open(self.log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(log_entry, ensure_ascii=False, default=str) + "\n")