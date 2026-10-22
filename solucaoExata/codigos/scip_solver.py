"""Backend SCIP para a formulacao de memory pools."""

from __future__ import annotations

import importlib
import time
import math
from typing import Any

from .model import Instance, model_parameters, objective_expressions

def solution_value(model, solution, expression) -> float:
    """Estima o valor numerico de uma expressao linear na solucao fornecida.

    Esta funcao encapsula a chamada a ``model.getSolVal`` para lidar com o caso
    em que a expressao e um numero constante, que nao possui o metodo ``getSolVal``.

    Args:
        model: Instancia do modelo SCIP.
        solution: Solucao a ser avaliada.
        expression: Expressao linear a ser avaliada.

    Returns:
        Valor numerico da expressao na solucao fornecida, ou o proprio numero caso a expressao seja constante.
    """
    if isinstance(expression, (int, float)):
        return float(expression)
    return float(model.getSolVal(solution, expression))

def solve(instance: Instance, time_limit: float | None = None) -> dict[str, Any]:
    """Constroi e resolve a mesma formulacao usando SCIP.

    Esta funcao e o adaptador do modelo para PySCIPOpt. Ela preserva os
    mesmos indices, variaveis, restricoes, pesos e normalizacoes usados pelo
    backend Gurobi, permitindo uma comparacao experimental justa.

    Args:
        instance: Dados validados da instancia a resolver.
        time_limit: Limite opcional de tempo em segundos.

    Returns:
        Dicionario com status, tempo, dimensao do modelo, gap e, quando ha
        solucao, os valores da funcao objetivo e dos criterios $R$, $M$ e $F$.

    Raises:
        RuntimeError: Se ``PySCIPOpt`` nao estiver instalado.
    """
    # Valida o limite de tempo opcional.
    if time_limit is not None:
        if (
            isinstance(time_limit, bool)
            or not isinstance(time_limit, (int, float))
            or not math.isfinite(time_limit)
            or 0 <= time_limit <= 1e20
        ):
            raise ValueError("time_limit deve ser um numero positivo finito ou None.")

    # Import tardio: a aplicacao pode ser inspecionada mesmo sem PySCIPOpt.
    try:
        scip = importlib.import_module("pyscipopt")
        Model = scip.Model
        quicksum = scip.quicksum
    except ImportError as error:
        raise RuntimeError("Instale PySCIPOpt para executar com SCIP.") from error

    # O backend SCIP reutiliza os mesmos parametros derivados do modelo comum.
    parameters = model_parameters(instance)
    model = Model("memory_pool_bin_packing")
    # Reduz a saida textual; os resultados vao para JSON e TXT.
    model.setIntParam("display/verblevel", 0)
    if time_limit is not None:
        model.setRealParam("limits/time", time_limit)

    # x[k,j] = 1 se o tipo k usar o pool j.
    x = {
        (operation, pool): model.addVar(vtype="B", name=f"x_{operation}_{pool}")
        for operation in instance.operations
        for pool in instance.pools
    }
    # u[k,j,t] = quantidade de execucoes iniciadas em t.
    starts = {
        (operation, pool, start): model.addVar(
            vtype="I", lb=0, name=f"u_{operation}_{pool}_{start}"
        )
        for operation in instance.operations
        for pool in instance.pools
        for start in parameters["starts"][operation]
    }
    # n[j] = pico de blocos necessario para o pool j.
    blocks = {
        pool: model.addVar(vtype="I", lb=0, name=f"n_{pool}") for pool in instance.pools
    }
    # z[j,b] = 1 quando o pool j ocupa a regiao b.
    installed = {
        (pool, region): model.addVar(vtype="B", name=f"z_{pool}_{region}")
        for pool in instance.pools
        for region in instance.regions
    }
    # n[j,b] = blocos de j reservados fisicamente em b.
    blocks_region = {
        (pool, region): model.addVar(vtype="I", lb=0, name=f"n_region_{pool}_{region}")
        for pool in instance.pools
        for region in instance.regions
    }
    # y[b] = 1 quando a regiao b e utilizada.
    used_region = {
        region: model.addVar(vtype="B", name=f"y_{region}")
        for region in instance.regions
    }
    variables = {
        "x": x,
        "starts": starts,
        "blocks": blocks,
        "installed": installed,
        "blocks_region": blocks_region,
        "used_region": used_region,
    }

    # Associacao exclusiva, compatibilidade e atendimento integral da demanda.
    for operation in instance.operations:
        model.addCons(quicksum(x[operation, pool] for pool in instance.pools) == 1)
        for pool in instance.pools:
            model.addCons(
                x[operation, pool] <= parameters["compatible"][operation, pool]
            )
            model.addCons(
                quicksum(
                    starts[operation, pool, start]
                    for start in parameters["starts"][operation]
                )
                == instance.demand[operation] * x[operation, pool]
            )

    # O pico temporal determina quantos blocos cada pool precisa ter.
    for pool in instance.pools:
        for period in range(instance.horizon):
            # Uma execucao ocupa period quando start <= period < start + duration.
            model.addCons(
                quicksum(
                    starts[operation, pool, start]
                    for operation in instance.operations
                    for start in parameters["starts"][operation]
                    if start <= period < start + instance.duration[operation]
                )
                <= blocks[pool]
            )
        # Cada pool e instalado em no maximo uma regiao.
        model.addCons(
            quicksum(installed[pool, region] for region in instance.regions) <= 1
        )
        # Soma das partes instaladas igual ao total do pool.
        model.addCons(
            blocks[pool]
            == quicksum(blocks_region[pool, region] for region in instance.regions)
        )
        for region in instance.regions:
            # Ligacao entre instalacao, quantidade de blocos e regiao ativada.
            model.addCons(installed[pool, region] <= blocks_region[pool, region])
            model.addCons(
                blocks_region[pool, region]
                <= parameters["max_blocks"][pool, region] * installed[pool, region]
            )
            model.addCons(installed[pool, region] <= used_region[region])
        for operation in instance.operations:
            # Uma classe escolhida so pode ser usada se houver instalacao.
            model.addCons(
                x[operation, pool]
                <= quicksum(installed[pool, region] for region in instance.regions)
            )

    # Capacidade fisica e segregacao por categoria em cada regiao.
    for region in instance.regions:
        model.addCons(
            quicksum(
                instance.block_size[pool] * blocks_region[pool, region]
                for pool in instance.pools
            )
            <= instance.region_capacity[region] * used_region[region]
        )
        for pool in instance.pools:
            for other_pool in instance.pools:
                # Impede misturar categorias distintas na mesma regiao.
                if instance.category[pool] != instance.category[other_pool]:
                    model.addCons(
                        installed[pool, region] + installed[other_pool, region] <= 1
                    )

    # Aplica o limite opcional de pools quando fornecido.
    if instance.max_pools is not None:
        model.addCons(
            quicksum(
                installed[pool, region]
                for pool in instance.pools
                for region in instance.regions
            )
            <= instance.max_pools
        )

    # Usa exatamente a mesma funcao objetivo ponderada do backend Gurobi.
    R, M, F, objective = objective_expressions(instance, variables, parameters)
    model.setObjective(objective, sense="minimize")
    # Captura a dimensao original antes do presolve para coincidir com o Gurobi.
    num_vars = model.getNVars()
    num_conss = model.getNConss()
    # Mede somente o tempo de resolucao, sem incluir a construcao do modelo.
    started = time.perf_counter()
    model.optimize()
    runtime = time.perf_counter() - started
    # Metricas basicas estao disponiveis mesmo sem uma solucao encontrada.
    result = {
        "solver": "SCIP",
        "status": str(model.getStatus()),
        "runtime": runtime,
        "variables": num_vars,
        "constraints": num_conss,
        "gap": None,
    }
    # Consulta os valores da solucao apenas quando SCIP encontrou uma.
    if model.getNSols() > 0:
        solution = model.getBestSol()
        result.update(
            {
                "objective": model.getSolObjVal(solution),
                "R": solution_value(model, solution, R),
                "M": solution_value(model, solution, M),
                "F": solution_value(model, solution, F),
                "gap": model.getGap(),
            }
        )
    return result
