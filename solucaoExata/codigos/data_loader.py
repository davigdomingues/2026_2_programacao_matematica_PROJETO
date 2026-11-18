"""Carregamento das instancias de entrada a partir de arquivos JSON."""

from __future__ import annotations

import json
from pathlib import Path

from .model import Instance


def load_instance(path: str | Path) -> Instance:
    """Le, converte e valida uma instancia armazenada em JSON."""
    input_path = Path(path)
    data = json.loads(input_path.read_text(encoding="utf-8"))
    instance = Instance(
        horizon=data["horizon"],
        demand=tuple(data["demand"]),
        duration=tuple(data["duration"]),
        memory=tuple(data["memory"]),
        operation_category=tuple(data["operation_category"]),
        block_size=tuple(data["block_size"]),
        region_capacity=tuple(data["region_capacity"]),
        category=tuple(data["category"]),
        weights=tuple(data.get("weights", (0.6, 0.3, 0.1))),
        max_pools=data.get("max_pools"),
    )
    instance.validate()
    return instance
