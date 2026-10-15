"""Persistencia dos resultados das simulacoes em JSON e TXT.

O JSON e destinado a processamento posterior; o TXT e destinado a leitura
rapida no editor ou a inclusao manual no relatorio.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .model import Instance


def save_results(path: str, instance: Instance, results: list[dict[str, Any]]) -> None:
    """Salva a instancia e os resultados em um arquivo JSON estruturado."""
    # Cria resultados/ ou qualquer pasta informada antes de escrever o arquivo.
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    # Converte tuplas e demais dados da instancia para tipos serializaveis.
    document = {
        "instance": {
            "horizon": instance.horizon,
            "demand": list(instance.demand),
            "duration": list(instance.duration),
            "memory": list(instance.memory),
            "block_size": list(instance.block_size),
            "region_capacity": list(instance.region_capacity),
            "category": list(instance.category),
            "weights": list(instance.weights),
            "max_pools": instance.max_pools,
        },
        "results": results,
    }
    # Indentacao torna o JSON adequado para leitura e versionamento.
    output.write_text(
        json.dumps(document, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def save_text_results(
    path: str, instance: Instance, results: list[dict[str, Any]]
) -> None:
    """Salva instancia e metricas em formato TXT para leitura direta."""
    # O diretorio e criado tambem quando o usuario escolhe um caminho novo.
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    # Cabecalho e parametros da instancia aparecem antes dos resultados.
    lines = [
        "RESULTADOS DAS SIMULACOES",
        "==========================",
        "",
        "INSTANCIA",
        f"horizon: {instance.horizon}",
        f"demand: {list(instance.demand)}",
        f"duration: {list(instance.duration)}",
        f"memory: {list(instance.memory)}",
        f"block_size: {list(instance.block_size)}",
        f"region_capacity: {list(instance.region_capacity)}",
        f"category: {list(instance.category)}",
        f"weights: {list(instance.weights)}",
        f"max_pools: {instance.max_pools}",
        "",
    ]
    # Cada solver recebe uma secao com todas as chaves retornadas pelo backend.
    for result in results:
        lines.append(str(result.get("solver", "SOLVER")).upper())
        lines.append("-" * len(lines[-1]))
        for key, value in result.items():
            # O nome do solver ja foi usado como titulo da secao.
            if key != "solver":
                lines.append(f"{key}: {value}")
        lines.append("")
    # Uma linha final facilita visualizacao em terminais e editores.
    output.write_text("\n".join(lines) + "\n", encoding="utf-8")
