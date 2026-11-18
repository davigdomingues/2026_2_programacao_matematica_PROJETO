"""Backend Gurobi para a formulacao de memory pools."""

from __future__ import annotations

import importlib
from typing import Any

from .model import (
    Instance,
    gurobi_value,
    model_parameters,
    objective_expressions,
    validate_time_limit,
)


def solve(instance: Instance, time_limit: float | None = None) -> dict[str, Any]:
    """Constroi e resolve a formulacao usando Gurobi.

    As variaveis criadas correspondem diretamente ao relatorio:
    ``x`` escolhe o pool, ``starts`` representa ``u[k,j,t]``, ``blocks``
    representa ``n[j]``, ``installed`` representa ``z[j,b]``,
    ``blocks_region`` representa ``n[j,b]`` e ``used_region`` representa
    ``y[b]``. As restricoes sao adicionadas em quatro grupos: associacao e
    demanda, ocupacao temporal, instalacao/capacidade e segregacao.

    Args:
        instance: Dados validados da instancia a resolver.
        time_limit: Limite opcional de tempo em segundos.

    Returns:
        Dicionario com status, tempo, dimensao do modelo, gap e, quando ha
        solucao, os valores da funcao objetivo e dos criterios $R$, $M$ e $F$.

    Raises:
        RuntimeError: Se ``gurobipy`` nao estiver instalado.
    """
    # Valida o limite de tempo opcional antes de inicializar o solver.
    validate_time_limit(time_limit)

    # O import tardio permite usar validacao e documentacao sem instalar os dois solvers.
    try:
        gp = importlib.import_module("gurobipy")
        GRB = gp.GRB
    except ImportError as error:
        raise RuntimeError("Instale gurobipy para executar com Gurobi.") from error

    # Parametros derivados e conjuntos admissiveis sao comuns aos dois backends.
    parameters = model_parameters(instance)
    # O modelo e silencioso porque as metricas serao gravadas no JSON/TXT.
    model = gp.Model("memory_pool_bin_packing")
    model.Params.OutputFlag = 0
    if time_limit is not None:
        model.Params.TimeLimit = time_limit

    # x[k,j] = 1 se o tipo k usar a classe de pool j.
    x = model.addVars(instance.operations, instance.pools, vtype=GRB.BINARY, name="x")
    # u[k,j,t] = quantidade de execucoes de k iniciadas em t usando j.
    starts = {
        (operation, pool, start): model.addVar(
            vtype=GRB.INTEGER, lb=0, name=f"u_{operation}_{pool}_{start}"
        )
        for operation in instance.operations
        for pool in instance.pools
        for start in parameters["starts"][operation]
    }
    # n[j] = pico de blocos necessarios no pool j.
    blocks = model.addVars(instance.pools, vtype=GRB.INTEGER, lb=0, name="n")
    # z[j,b] = 1 se o pool j for instalado na regiao b.
    installed = model.addVars(
        instance.pools, instance.regions, vtype=GRB.BINARY, name="z"
    )
    # n[j,b] = quantidade de blocos j efetivamente reservada em b.
    blocks_region = model.addVars(
        instance.pools, instance.regions, vtype=GRB.INTEGER, lb=0, name="n_region"
    )
    # y[b] = 1 se a regiao b for ativada.
    used_region = model.addVars(instance.regions, vtype=GRB.BINARY, name="y")
    # Dicionario usado pela funcao objetivo comum aos dois solvers.
    variables = {
        "x": x,
        "starts": starts,
        "blocks": blocks,
        "installed": installed,
        "blocks_region": blocks_region,
        "used_region": used_region,
    }

    # Cada tipo escolhe exatamente um pool e distribui toda a sua demanda.
    for operation in instance.operations:
        model.addConstr(sum(x[operation, pool] for pool in instance.pools) == 1)
        for pool in instance.pools:
            model.addConstr(
                x[operation, pool] <= parameters["compatible"][operation, pool]
            )
            model.addConstr(
                sum(
                    starts[operation, pool, start]
                    for start in parameters["starts"][operation]
                )
                == instance.demand[operation] * x[operation, pool]
            )

    # Dimensiona cada pool pelo maior numero de operacoes simultaneas.
    for pool in instance.pools:
        for period in range(instance.horizon):
            # Somente inicios t com t <= period < t + L_k ocupam o periodo.
            model.addConstr(
                sum(
                    starts[operation, pool, start]
                    for operation in instance.operations
                    for start in parameters["starts"][operation]
                    if start <= period < start + instance.duration[operation]
                )
                <= blocks[pool]
            )
        # Um pool nao pode ser dividido entre duas regioes.
        model.addConstr(
            sum(installed[pool, region] for region in instance.regions) <= 1
        )
        # A quantidade total e a soma das quantidades instaladas nas regioes.
        model.addConstr(
            blocks[pool]
            == sum(blocks_region[pool, region] for region in instance.regions)
        )
        for region in instance.regions:
            # Pool instalado implica pelo menos um bloco e respeita U[j,b].
            model.addConstr(installed[pool, region] <= blocks_region[pool, region])
            model.addConstr(
                blocks_region[pool, region]
                <= parameters["max_blocks"][pool, region] * installed[pool, region]
            )
            # Nenhum pool pode ocupar uma regiao que nao esteja ativada.
            model.addConstr(installed[pool, region] <= used_region[region])
        for operation in instance.operations:
            # Uma classe usada por uma operacao precisa estar instalada.
            model.addConstr(
                x[operation, pool]
                <= sum(installed[pool, region] for region in instance.regions)
            )

    # Restrições proprias das regioes: capacidade e segregacao de categorias.
    for region in instance.regions:
        model.addConstr(
            sum(
                instance.block_size[pool] * blocks_region[pool, region]
                for pool in instance.pools
            )
            <= instance.region_capacity[region] * used_region[region]
        )
        for pool in instance.pools:
            for other_pool in instance.pools:
                # A mesma regiao pode ter pools da mesma categoria, mas nao de categorias distintas.
                if instance.category[pool] != instance.category[other_pool]:
                    model.addConstr(
                        installed[pool, region] + installed[other_pool, region] <= 1
                    )

    # Restricao opcional para limitar a quantidade de pools instalados.
    if instance.max_pools is not None:
        model.addConstr(
            sum(
                installed[pool, region]
                for pool in instance.pools
                for region in instance.regions
            )
            <= instance.max_pools
        )

    # Define e minimiza a soma ponderada normalizada de R, M e F.
    R, M, F, objective = objective_expressions(instance, variables, parameters)
    model.setObjective(objective, GRB.MINIMIZE)
    model.update()
    # Otimizacao efetiva do modelo
    try:
        model.optimize()
    # Tratamento de erro caso a licenca seja excedida
    except gp.GurobiError as error:
        if error.errno == GRB.Error.SIZE_LIMIT_EXCEEDED:
            return {
                "solver": "Gurobi",
                "status": "LICENSE_LIMIT",
                "runtime": 0.0,
                "variables": model.NumVars,
                "constraints": model.NumConstrs,
                "gap": None,
                "error": str(error),
            }
        raise  # Caso o erro nao seja de licenca, ele sera lancado.
    # Metadados disponiveis mesmo quando nao existe solucao inteira.
    result = {
        "solver": "Gurobi",
        "status": {
            2: "OPTIMAL",
            3: "INFEASIBLE",
            4: "INF_OR_UNBD",
            9: "TIME_LIMIT",
        }.get(model.Status, str(model.Status)),
        "runtime": model.Runtime,
        "variables": model.NumVars,
        "constraints": model.NumConstrs,
        "gap": None,
    }
    # Valores dos criterios so sao consultados quando o solver encontrou uma solucao.
    if model.SolCount:
        result.update(
            {
                "objective": model.ObjVal,
                "R": gurobi_value(R),
                "M": gurobi_value(M),
                "F": gurobi_value(F),
                "gap": model.MIPGap,
            }
        )
    return result
