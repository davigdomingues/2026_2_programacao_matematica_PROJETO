"""Persistencia dos resultados das simulacoes em JSON e TXT.

O JSON e destinado a processamento posterior; o TXT e destinado a leitura
rapida no editor ou a inclusao manual no relatorio.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .model import Instance


def build_conclusions(results: list[dict[str, Any]]) -> list[str]:
    """Monta um resumo textual a partir das metricas retornadas pelos solvers."""
    # As frases sao acumuladas e inseridas diretamente na secao CONCLUSOES do TXT.
    conclusions: list[str] = []
    # Solvers indisponiveis nao participam da comparacao de solucoes.
    available = [result for result in results if result.get("status") != "UNAVAILABLE"]
    # A chave objective indica que o backend encontrou uma solucao utilizavel.
    with_solution = [result for result in available if "objective" in result]

    # Uma execucao sem solvers selecionados tem uma mensagem especifica.
    if not results:
        return ["Nenhum solver foi selecionado para a execucao."]

    # Registra individualmente indisponibilidade ou ausencia de solucao.
    for result in results:
        solver = str(result.get("solver", "SOLVER"))
        status = result.get("status", "DESCONHECIDO")
        if status == "UNAVAILABLE":
            conclusions.append(f"{solver}: solver indisponivel nesta execucao.")
        elif "objective" not in result:
            conclusions.append(
                f"{solver}: terminou com status {status}, mas nao encontrou uma solucao."
            )

    # Sem solucoes, nao existem metricas para comparar.
    if not with_solution:
        conclusions.append("Nenhum solver encontrou uma solucao para comparar.")
        return conclusions

    # Apenas os solvers que declararam otimalidade entram nesta mensagem.
    optimal = [
        result
        for result in with_solution
        if str(result.get("status", "")).lower() == "optimal"
    ]
    if optimal:
        names = ", ".join(str(result.get("solver", "SOLVER")) for result in optimal)
        conclusions.append(f"Solucao otima encontrada por: {names}.")
    else:
        conclusions.append(
            "Ha pelo menos uma solucao, mas nenhum solver declarou otimalidade."
        )

    # Comparacoes entre solvers so fazem sentido quando ha mais de uma solucao.
    if len(with_solution) > 1:
        # Valores com diferenca de ate 1e-9 sao tratados como equivalentes.
        objectives = [float(result["objective"]) for result in with_solution]
        if max(objectives) - min(objectives) <= 1e-9:
            conclusions.append(
                f"Valor da funcao objetivo: {objectives[0]:.6f}; os solvers obtiveram resultados equivalentes."
            )
        else:
            best = min(with_solution, key=lambda result: float(result["objective"]))
            conclusions.append(
                f"Menor valor da funcao objetivo: {float(best['objective']):.6f} ({best.get('solver', 'SOLVER')})."
            )
        # O runtime ausente recebe infinito para nao ser escolhido como menor tempo.
        fastest = min(
            with_solution, key=lambda result: float(result.get("runtime", float("inf")))
        )
        conclusions.append(
            f"Menor tempo de execucao: {float(fastest.get('runtime', 0)):.6f} s ({fastest.get('solver', 'SOLVER')})."
        )
        # R, M e F so sao comparados se existirem em todos os resultados.
        metrics = ("R", "M", "F")
        if all(
            all(
                metric in result
                and abs(float(result[metric]) - float(with_solution[0][metric])) <= 1e-9
                for metric in metrics
            )
            for result in with_solution[1:]
        ):
            conclusions.append("Os solvers tambem coincidiram nos valores de R, M e F.")
    else:
        # Com um unico solver, apenas o objetivo desse resultado e apresentado.
        result = with_solution[0]
        conclusions.append(
            f"Valor da funcao objetivo: {float(result['objective']):.6f}."
        )

    return conclusions


def save_results(path: str, instance: Instance, results: list[dict[str, Any]]) -> None:
    """Salva a instancia e os resultados em um arquivo JSON estruturado."""
    # Cria resultados/ ou qualquer pasta informada antes de escrever o arquivo.
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    # Converte tuplas e demais dados da instancia para tipos serializaveis.
    document = {
        "instance": {
            # Listas sao usadas para que os vetores sejam serializados como arrays JSON.
            "horizon": instance.horizon,
            "demand": list(instance.demand),
            "duration": list(instance.duration),
            "memory": list(instance.memory),
            "operation_category": list(instance.operation_category),
            "block_size": list(instance.block_size),
            "region_capacity": list(instance.region_capacity),
            "category": list(instance.category),
            "weights": list(instance.weights),
            "max_pools": instance.max_pools,
        },
        # Os resultados sao mantidos sem filtragem para preservar metricas e erros.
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
        f"operation_category: {list(instance.operation_category)}",
        f"block_size: {list(instance.block_size)}",
        f"region_capacity: {list(instance.region_capacity)}",
        f"category: {list(instance.category)}",
        f"weights: {list(instance.weights)}",
        f"max_pools: {instance.max_pools}",
        "",
    ]
    # Cada solver recebe uma secao com todas as chaves retornadas pelo backend.
    for result in results:
        # O nome do solver funciona como titulo e facilita a leitura do relatorio.
        lines.append(str(result.get("solver", "SOLVER")).upper())
        lines.append("-" * len(lines[-1]))
        for key, value in result.items():
            # O nome do solver ja foi usado como titulo da secao.
            if key != "solver":
                lines.append(f"{key}: {value}")
        lines.append("")
    lines.extend(["CONCLUSOES", "==========", *build_conclusions(results), ""])
    # Uma linha final facilita visualizacao em terminais e editores.
    output.write_text("\n".join(lines) + "\n", encoding="utf-8")
