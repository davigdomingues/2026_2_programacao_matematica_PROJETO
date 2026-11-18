"""Persistencia dos resultados das simulacoes em JSON e TXT.

O JSON e destinado a processamento posterior; o TXT e destinado a leitura
rapida no editor ou a inclusao manual no relatorio.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

from .model import Instance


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
            "nao admite solucao inteira factivel."
        )
    return reasons


def build_conclusions(
    results: list[dict[str, Any]], instance: Instance | None = None
) -> list[str]:
    """Monta um resumo textual a partir das metricas retornadas pelos solvers."""
    # As frases sao acumuladas e inseridas diretamente na secao CONCLUSOES do TXT.
    conclusions: list[str] = []
    # Solvers indisponiveis nao participam da comparacao de solucoes.
    available = [result for result in results if result.get("status") not in ("UNAVAILABLE", "LICENSE_LIMIT")]
    # A chave objective indica que o backend encontrou uma solucao utilizavel.
    with_solution = [result for result in available if "objective" in result]

    # Uma execucao sem solvers selecionados tem uma mensagem especifica.
    if not results:
        return ["Nenhum solver foi selecionado para a execucao."]

    # Registra individualmente indisponibilidade, limite de licenca ou ausencia de solucao.
    for result in results:
        solver = str(result.get("solver", "SOLVER"))
        status = result.get("status", "DESCONHECIDO")
        if status == "UNAVAILABLE":
            conclusions.append(f"{solver}: solver indisponivel nesta execucao.")
        elif status == "LICENSE_LIMIT":
            conclusions.append(
                f"{solver}: modelo ({result.get('variables')} variaveis, "
                f"{result.get('constraints')} restricoes) excedeu o limite da "
                "licenca restrita (2000 variaveis/restricoes)."
            )
        elif status == "INVALID_INSTANCE":
            conclusions.append(
                f"{solver}: instancia barrada na validacao estrutural previa "
                f"({result.get('error', 'dados invalidos')})."
            )
        elif "objective" not in result:
            conclusions.append(
                f"{solver}: terminou com status {status}, mas nao encontrou uma solucao."
            )

    # Sem solucoes, diagnostica inviabilidade ou encerramento prematuro.
    if not with_solution:
        conclusions.append("Nenhum solver encontrou uma solucao para comparar.")
        infeasible = [
            result
            for result in available
            if str(result.get("status", "")).lower() in ("infeasible", "inf_or_unbd")
        ]
        if infeasible:
            names = ", ".join(str(r.get("solver", "SOLVER")) for r in infeasible)
            conclusions.append(
                f"Inviabilidade comprovada matematicamente por: {names}."
            )
            if len(infeasible) > 1:
                fastest_inf = min(
                    infeasible,
                    key=lambda r: float(r.get("runtime", float("inf"))),
                )
                conclusions.append(
                    "Menor tempo para certificar inviabilidade: "
                    f"{float(fastest_inf.get('runtime', 0.0)):.6f} s "
                    f"({fastest_inf.get('solver', 'SOLVER')})."
                )
            if instance is not None:
                conclusions.extend(diagnose_infeasibility(instance))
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

    # Solvers que encontraram solucao factivel mas pararam por limite de tempo.
    suboptimal = [
        result
        for result in with_solution
        if str(result.get("status", "")).lower() != "optimal"
    ]
    for sub in suboptimal:
        sub_solver = str(sub.get("solver", "SOLVER"))
        sub_status = str(sub.get("status", "DESCONHECIDO"))
        sub_gap = sub.get("gap")
        gap_str = f"{float(sub_gap) * 100:.2f}%" if sub_gap is not None else "N/A"
        conclusions.append(
            f"{sub_solver}: encerrou em {sub_status} com solucao factivel "
            f"(gap de otimalidade: {gap_str})."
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
        slowest = max(
            with_solution, key=lambda result: float(result.get("runtime", 0.0))
        )
        fast_time = float(fastest.get("runtime", 0.0))
        slow_time = float(slowest.get("runtime", 0.0))
        if fast_time > 0 and slow_time > fast_time:
            conclusions.append(
                f"Razao de desempenho (speedup): {fastest.get('solver', 'SOLVER')} foi "
                f"{slow_time / fast_time:.2f}x mais rapido que {slowest.get('solver', 'SOLVER')}."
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
            resumo_rmf = "; ".join(
                f"{r.get('solver', 'SOLVER')}=(R={float(r['R']):.1f}, M={float(r['M']):.1f}, F={float(r['F']):.1f})"
                for r in with_solution
                if all(m in r for m in metrics)
            )
            if resumo_rmf:
                conclusions.append(
                    f"Diferenca nos criterios entre os solvers: {resumo_rmf}."
                )
    else:
        # Com um unico solver, apenas o objetivo desse resultado e apresentado.
        result = with_solution[0]
        conclusions.append(
            f"Valor da funcao objetivo: {float(result['objective']):.6f}."
        )

    # Analise estrutural e fisica da melhor solucao encontrada.
    best_sol = min(with_solution, key=lambda r: float(r["objective"]))
    num_vars = best_sol.get("variables")
    num_conss = best_sol.get("constraints")
    if num_vars is not None and num_conss is not None:
        porte = (
            "grande porte"
            if int(num_vars) >= 1000 or int(num_conss) >= 1200
            else "medio porte"
            if int(num_vars) >= 600
            else "pequeno porte"
        )
        conclusions.append(
            f"Porte do modelo MILP: {num_vars} variaveis e {num_conss} restricoes ({porte})."
        )

    if instance is not None and all(m in best_sol for m in ("R", "M", "F")):
        best_r = float(best_sol["R"])
        best_m = float(best_sol["M"])
        best_f = float(best_sol["F"])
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
    lines.extend(["CONCLUSOES", "==========", *build_conclusions(results, instance), ""])
    # Uma linha final facilita visualizacao em terminais e editores.
    output.write_text("\n".join(lines) + "\n", encoding="utf-8")


def save_invalid_instance_results(
    json_path: str,
    text_path: str,
    raw_instance: dict[str, Any],
    error_message: str,
    solver_names: list[str],
) -> None:
    """Persiste resultados quando a instancia e barrada na validacao previa."""
    results = [
        {
            "solver": "Gurobi" if name.lower() == "gurobi" else name.upper(),
            "status": "INVALID_INSTANCE",
            "error": error_message,
        }
        for name in solver_names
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
    lines = [
        "RESULTADOS DAS SIMULACOES",
        "==========================",
        "",
        "INSTANCIA",
        f"horizon: {raw_instance.get('horizon')}",
        f"demand: {raw_instance.get('demand')}",
        f"duration: {raw_instance.get('duration')}",
        f"memory: {raw_instance.get('memory')}",
        f"operation_category: {raw_instance.get('operation_category')}",
        f"block_size: {raw_instance.get('block_size')}",
        f"region_capacity: {raw_instance.get('region_capacity')}",
        f"category: {raw_instance.get('category')}",
        f"weights: {raw_instance.get('weights', [0.6, 0.3, 0.1])}",
        f"max_pools: {raw_instance.get('max_pools')}",
        "",
    ]
    for result in results:
        lines.append(str(result.get("solver", "SOLVER")).upper())
        lines.append("-" * len(lines[-1]))
        for key, value in result.items():
            if key != "solver":
                lines.append(f"{key}: {value}")
        lines.append("")
    lines.extend(["CONCLUSOES", "==========", *build_conclusions(results, None), ""])
    text_out.write_text("\n".join(lines) + "\n", encoding="utf-8")
