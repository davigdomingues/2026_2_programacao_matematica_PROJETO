"""Persistencia dos resultados do Algoritmo Genetico em JSON e TXT.

O JSON e destinado a processamento posterior; o TXT e destinado a leitura
rapida no editor ou a inclusao manual no relatorio.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

from .model import Instance

SOLVER_NAME = "Algoritmo Genético"
NESTED_RESULT_KEYS = frozenset(
    {
        "solver",
        "configuracao",
        "cromossomos",
        "mapa_espacial",
        "cronograma_temporal",
        "historico_fitness",
    }
)
OPTIONAL_NONE_KEYS = frozenset(
    {
        "time_limit",
        "max_evaluations",
        "orcamento_cumprido",
        "max_sem_melhora",
        "geracao_convergencia",
        "exact_reference",
        "gap",
    }
)


def build_ga_result_record(
    result: dict[str, Any],
    configuracao: dict[str, Any],
    *,
    seed: int,
    time_limit: float | None,
    max_evaluations: int | None,
    tol_melhora: float,
    max_sem_melhora: int | None,
    exact_ref_obj: float | None = None,
) -> dict[str, Any]:
    """Converte o retorno de run_genetic em um registro serializavel em JSON."""
    factivel = bool(result["factivel"])
    fitness = result.get("fitness")
    fitness_val = float(fitness) if fitness is not None else None
    inspecao = result.get("inspecao", {})

    exact_reference: float | None = None
    gap: float | None = None
    if factivel and fitness_val is not None and exact_ref_obj is not None and exact_ref_obj > 0.0:
        exact_reference = float(exact_ref_obj)
        gap = max(0.0, (fitness_val - exact_reference) / exact_reference)

    geracao_conv = result.get("geracao_convergencia")

    return {
        "solver": SOLVER_NAME,
        "configuracao_nome": configuracao["nome"],
        "status": "FEASIBLE" if factivel else "INFEASIBLE",
        "motivo_encerramento": result["motivo_encerramento"],
        "runtime": float(result["tempo_execucao"]),
        "tempo_convergencia": (
            float(result["tempo_convergencia"])
            if result.get("tempo_convergencia") is not None
            else None
        ),
        "geracao_convergencia": int(geracao_conv) if geracao_conv is not None else None,
        "seed": seed,
        "time_limit": time_limit,
        "max_evaluations": max_evaluations,
        "orcamento_cumprido": result.get("orcamento_cumprido"),
        "pop_size": int(configuracao["pop_size"]),
        "tol_melhora": float(tol_melhora),
        "max_sem_melhora": max_sem_melhora,
        "crossover_rate": float(configuracao["cruzamento"]["taxa"]),
        "mutation_rate": float(configuracao["mutacao"]["taxa"]),
        "elite_perc": float(configuracao["substituicao"]["taxa_elitismo"]),
        "worst_perc": float(configuracao["substituicao"]["taxa_piores"]),
        "generations": int(result["geracoes_executadas"]),
        "crossovers": int(result["total_crossovers"]),
        "mutations": int(result["total_mutacoes"]),
        "avaliacoes_efetivas": int(result["avaliacoes_efetivas"]),
        "factivel": factivel,
        "exact_reference": exact_reference,
        "gap": gap,
        "objective": fitness_val if factivel else None,
        "fitness": fitness_val,
        "R": float(result["R"]) if result.get("R") is not None else None,
        "M": float(result["M"]) if result.get("M") is not None else None,
        "F": float(result["F"]) if result.get("F") is not None else None,
        "configuracao": configuracao,
        "cromossomos": {
            "pool_chromo": [int(v) for v in result["pool_chromo"]],
            "ops_order_chromo": [int(v) for v in result["ops_order_chromo"]],
            "pool_order_chromo": [int(v) for v in result["pool_order_chromo"]],
        },
        "mapa_espacial": inspecao.get("mapa_espacial", []),
        "cronograma_temporal": inspecao.get("cronograma_temporal", []),
        "historico_fitness": [float(v) for v in result.get("historico_fitness", [])],
    }


def diagnose_infeasibility(instance: Instance) -> list[str]:
    """Identifica causas estruturais e combinatorias de inviabilidade na instancia."""
    reasons: list[str] = []
    active_ops = [op for op in instance.operations if instance.demand[op] > 0]
    active_categories = sorted(
        {instance.operation_category[op] for op in active_ops}
    )
    num_regions = len(instance.region_capacity)
    max_region_cap = max(instance.region_capacity)
    total_sram = sum(instance.region_capacity)

    # 1. Segregacao de categorias vs numero de regioes de SRAM.
    if len(active_categories) > num_regions:
        reasons.append(
            "Diagnostico (segregacao de categorias): existem "
            f"{len(active_categories)} categorias ativas ({', '.join(active_categories)}) "
            f"para apenas {num_regions} regioes de SRAM disponiveis, violando a "
            "restricao de isolamento espacial entre categorias distintas."
        )

    # 2. Limite global de pools instalados (max_pools).
    if instance.max_pools is not None and instance.max_pools < len(active_categories):
        reasons.append(
            f"Diagnostico (limite de pools): max_pools={instance.max_pools} e inferior "
            f"ao minimo de {len(active_categories)} pools exigido pelas categorias "
            f"ativas ({', '.join(active_categories)})."
        )

    # 3. Analise de pico temporal por operacao e indivisibilidade espacial de pool.
    min_op_block: dict[int, int] = {}
    for op in active_ops:
        compat_blocks = [
            instance.block_size[pool]
            for pool in instance.pools
            if instance.block_size[pool] >= instance.memory[op]
            and instance.category[pool] == instance.operation_category[op]
        ]
        if not compat_blocks:
            reasons.append(
                f"Diagnostico (sem pool compativel): a operacao {op} "
                f"(categoria={instance.operation_category[op]}, memoria={instance.memory[op]} B) "
                "nao possui pool candidato compativel."
            )
            continue
        c_min = min(compat_blocks)
        min_op_block[op] = c_min
        peak_execs = math.ceil(
            (instance.demand[op] * instance.duration[op]) / instance.horizon
        )
        peak_bytes = peak_execs * c_min
        if c_min > max_region_cap:
            reasons.append(
                f"Diagnostico (bloco incompativel com regioes): a operacao {op} "
                f"exige bloco minimo de {c_min} B, maior que a capacidade da maior "
                f"regiao de SRAM ({max_region_cap} B)."
            )
        elif peak_bytes > max_region_cap:
            reasons.append(
                f"Diagnostico (indivisibilidade de pool e pico temporal): a operacao {op} "
                f"(demanda={instance.demand[op]}, duracao={instance.duration[op]}, "
                f"horizon={instance.horizon}) exige pico minimo de {peak_execs} blocos "
                f"simultaneos de {c_min} B ({peak_bytes} B contiguos), excedendo a maior "
                f"regiao individual de SRAM ({max_region_cap} B)."
            )

    # 4. Carga temporal minima por categoria e capacidade total de SRAM.
    if all(op in min_op_block for op in active_ops):
        total_cat_min_bytes = 0
        min_pools_needed = 0
        for cat in active_categories:
            cat_ops = [op for op in active_ops if instance.operation_category[op] == cat]
            cat_byte_periods = sum(
                instance.demand[op] * instance.duration[op] * min_op_block[op]
                for op in cat_ops
            )
            cat_min_simul_bytes = math.ceil(cat_byte_periods / instance.horizon)
            total_cat_min_bytes += cat_min_simul_bytes
            min_pools_needed += max(1, math.ceil(cat_min_simul_bytes / max_region_cap))

        if total_cat_min_bytes > total_sram:
            reasons.append(
                "Diagnostico (capacidade global de SRAM insuficiente): o limite inferior "
                f"de memoria simultanea no horizonte H={instance.horizon} e de pelo menos "
                f"{total_cat_min_bytes} B, superando a capacidade total somada das regioes "
                f"de SRAM ({total_sram} B)."
            )

        if (
            instance.max_pools is not None
            and instance.max_pools >= len(active_categories)
            and min_pools_needed > instance.max_pools
        ):
            reasons.append(
                f"Diagnostico (limite de pools vs capacidade regional): a carga exige "
                f"ao menos {min_pools_needed} pools distintos para caber nas regioes "
                f"de SRAM (max {max_region_cap} B por regiao), mas max_pools={instance.max_pools}."
            )

    if not reasons:
        reasons.append(
            "Diagnostico (acoplamento temporal e empacotamento discreto): a combinacao "
            "de picos de execucao simultanea, tamanhos discretos de blocos, segregacao "
            f"de categorias e capacidades regionais {list(instance.region_capacity)} "
            "nao permitiu ao Algoritmo Genetico encontrar solucao factivel."
        )
    return reasons


def _format_closure_detail(result: dict[str, Any]) -> str | None:
    motivo = result.get("motivo_encerramento")
    generations = result.get("generations")
    if motivo == "estagnacao":
        return (
            f"Encerramento: parada antecipada na geracao {generations} "
            f"({result.get('max_sem_melhora')} geracoes sem melhora > {result.get('tol_melhora')})."
        )
    if motivo == "limite_tempo":
        return (
            f"Encerramento: limite de tempo ({result.get('time_limit')} s) "
            f"atingido na geracao {generations}."
        )
    if motivo == "limite_avaliacoes":
        return (
            f"Encerramento: limite de avaliacoes ({result.get('max_evaluations')}) "
            f"atingido na geracao {generations}."
        )
    if motivo == "limite_geracoes":
        return f"Encerramento: limite de geracoes ({generations}) atingido."
    if motivo == "sem_novas_avaliacoes":
        return "Encerramento: taxas de cruzamento e mutacao nulas (sem novas avaliacoes)."
    return None


def build_conclusions(
    results: list[dict[str, Any]], instance: Instance | None = None
) -> list[str]:
    """Monta um resumo textual a partir das metricas da execucao do AG."""
    conclusions: list[str] = []
    if not results:
        return ["Nenhum resultado foi registrado para a execucao."]

    result = results[0]
    solver = str(result.get("solver", SOLVER_NAME))
    status = str(result.get("status", "DESCONHECIDO"))

    if status == "INVALID_INSTANCE":
        conclusions.append(
            f"{solver}: instancia barrada na validacao estrutural previa "
            f"({result.get('error', 'dados invalidos')})."
        )
        return conclusions

    closure_detail = _format_closure_detail(result)

    if status != "FEASIBLE" or result.get("objective") is None:
        conclusions.append(
            f"{solver}: encerrou sem solucao factivel "
            f"(melhor fitness penalizado: {result.get('fitness')})."
        )
        if closure_detail is not None:
            conclusions.append(closure_detail)
        if instance is not None:
            conclusions.extend(diagnose_infeasibility(instance))
        return conclusions

    objective = float(result["objective"])
    conclusions.append("Solucao factivel encontrada pelo Algoritmo Genetico.")
    conclusions.append(f"Valor da funcao objetivo: {objective:.6f}.")
    gap = result.get("gap")
    exact_ref = result.get("exact_reference")
    if gap is not None and exact_ref is not None:
        conclusions.append(
            f"Comparacao com referencia exata ({float(exact_ref):.6f}): "
            f"gap relativo de {float(gap) * 100.0:.2f}%."
        )
    conv_time = result.get("tempo_convergencia")
    conv_gen = result.get("geracao_convergencia")
    gens = result.get("generations", 0)
    if conv_time is not None and conv_gen is not None:
        conclusions.append(
            f"Desempenho evolutivo: convergiu na geracao {conv_gen}/{gens} em "
            f"{float(conv_time):.6f} s (tempo total: {float(result.get('runtime', 0.0)):.6f} s)."
        )
    if closure_detail is not None:
        conclusions.append(closure_detail)

    if instance is not None and all(result.get(m) is not None for m in ("R", "M", "F")):
        best_r = float(result["R"])
        best_m = float(result["M"])
        best_f = float(result["F"])
        total_sram = sum(instance.region_capacity)
        raw_memory = sum(q * s for q, s in zip(instance.demand, instance.memory))
        total_execs = sum(instance.demand)
        conclusions.append(
            f"Analise de capacidade (R e M): reservou R={best_r:.1f} B de {total_sram} B "
            f"disponiveis ({100.0 * best_r / total_sram:.1f}% da SRAM total) e ocupou "
            f"M={best_m:.1f} B em pools ({100.0 * best_m / max(1.0, best_r):.1f}% da capacidade ativada)."
        )
        if best_f <= 1e-9:
            conclusions.append(
                "Analise de fragmentacao (F): F=0.0 B (alocacao exata sem desperdicio interno nos blocos)."
            )
        else:
            conclusions.append(
                f"Analise de fragmentacao (F): F={best_f:.1f} B acumulados em "
                f"{total_execs} execucoes (media de {best_f / max(1, total_execs):.2f} B por execucao)."
            )
        if best_m > 0 and raw_memory > best_m:
            conclusions.append(
                f"Eficiencia de reutilizacao temporal: {raw_memory} B de demanda bruta "
                f"acumulada atendidos com M={best_m:.1f} B de pools fisicos "
                f"(fator de reuso temporal de {raw_memory / best_m:.2f}x no horizonte H={instance.horizon})."
            )

    return conclusions


def _instance_to_dict(instance: Instance) -> dict[str, Any]:
    return {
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
    }


def _instance_lines(instance_dict: dict[str, Any]) -> list[str]:
    return [
        "RESULTADOS DAS SIMULACOES",
        "==========================",
        "",
        "INSTANCIA",
        f"horizon: {instance_dict.get('horizon')}",
        f"demand: {instance_dict.get('demand')}",
        f"duration: {instance_dict.get('duration')}",
        f"memory: {instance_dict.get('memory')}",
        f"operation_category: {instance_dict.get('operation_category')}",
        f"block_size: {instance_dict.get('block_size')}",
        f"region_capacity: {instance_dict.get('region_capacity')}",
        f"category: {instance_dict.get('category')}",
        f"weights: {instance_dict.get('weights', [0.6, 0.3, 0.1])}",
        f"max_pools: {instance_dict.get('max_pools')}",
        "",
    ]


def _append_spatial_and_temporal_sections(
    lines: list[str], result: dict[str, Any], horizon: int
) -> None:
    mapa = result.get("mapa_espacial")
    if mapa:
        lines.append("MAPA ESPACIAL (REGIOES DE SRAM)")
        lines.append("-------------------------------")
        for regiao in mapa:
            status = f"ATIVA [Categoria: {regiao['categoria']}]" if regiao["ativa"] else "INATIVA"
            lines.append(
                f"Regiao {regiao['regiao']} ({status}): "
                f"{regiao['bytes_usados']}/{regiao['capacidade_total']} bytes"
            )
            for pool in regiao["pools"]:
                lines.append(
                    f"  -> Pool {pool['pool']}: {pool['blocos']} blocos x {pool['block_size']}B "
                    f"= {pool['bytes']}B (offset {pool['offset_inicio']}..{pool['offset_fim']})"
                )
        lines.append("")

    cronograma = result.get("cronograma_temporal")
    if cronograma:
        lines.append("CRONOGRAMA TEMPORAL POR POOL")
        lines.append("----------------------------")
        for item in cronograma:
            lines.append(
                f"Pool {item['pool']} (bloco={item['block_size']}B, pico={item['pico_blocos']} blocos) "
                f"| Ops associadas: {item['operacoes_associadas']}"
            )
            lines.append(
                f"  Ocupacao por periodo [0..{horizon - 1}]: {item['ocupacao_por_periodo']}"
            )
            for ex in item["execucoes"]:
                lines.append(
                    f"    Op {ex['operacao']} (s={ex['memoria']}B): t in [{ex['inicio']}, {ex['fim']}]"
                )
        lines.append("")


def save_results(
    path: str | Path, instance: Instance, results: list[dict[str, Any]]
) -> None:
    """Salva a instancia e os resultados em um arquivo JSON estruturado."""
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    document = {
        "instance": _instance_to_dict(instance),
        "results": results,
    }
    output.write_text(
        json.dumps(document, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def _should_skip_text_key(key: str, value: Any, status: str) -> bool:
    if key in NESTED_RESULT_KEYS or key == "factivel":
        return True
    if key in OPTIONAL_NONE_KEYS and value is None:
        return True
    if status == "FEASIBLE" and key == "fitness":
        return True
    if status == "INFEASIBLE" and key == "objective":
        return True
    return False


def save_text_results(
    path: str | Path, instance: Instance, results: list[dict[str, Any]]
) -> None:
    """Salva instancia, metricas, mapas e conclusoes em formato TXT legivel."""
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    lines = _instance_lines(_instance_to_dict(instance))

    for result in results:
        titulo = str(result.get("solver", SOLVER_NAME)).upper()
        status = str(result.get("status", ""))
        lines.append(titulo)
        lines.append("-" * len(titulo))
        for key, value in result.items():
            if not _should_skip_text_key(key, value, status):
                lines.append(f"{key}: {value}")
        lines.append("")
        _append_spatial_and_temporal_sections(lines, result, instance.horizon)

    lines.extend(["CONCLUSOES", "==========", *build_conclusions(results, instance), ""])
    output.write_text("\n".join(lines) + "\n", encoding="utf-8")


def save_invalid_instance_results(
    json_path: str | Path,
    text_path: str | Path,
    raw_instance: dict[str, Any],
    error_message: str,
) -> None:
    """Persiste resultados quando a instancia e barrada na validacao previa."""
    results = [
        {
            "solver": SOLVER_NAME,
            "status": "INVALID_INSTANCE",
            "error": error_message,
        }
    ]
    json_out = Path(json_path)
    json_out.parent.mkdir(parents=True, exist_ok=True)
    document = {
        "instance": raw_instance,
        "results": results,
    }
    json_out.write_text(
        json.dumps(document, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    text_out = Path(text_path)
    text_out.parent.mkdir(parents=True, exist_ok=True)
    lines = _instance_lines(raw_instance)
    for result in results:
        titulo = str(result.get("solver", SOLVER_NAME)).upper()
        lines.append(titulo)
        lines.append("-" * len(titulo))
        for key, value in result.items():
            if key not in NESTED_RESULT_KEYS:
                lines.append(f"{key}: {value}")
        lines.append("")
    lines.extend(["CONCLUSOES", "==========", *build_conclusions(results, None), ""])
    text_out.write_text("\n".join(lines) + "\n", encoding="utf-8")
