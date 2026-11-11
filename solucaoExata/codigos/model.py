"""Dados e expressoes comuns da formulacao de memory pools."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Instance:
    """Dados imutaveis de uma instancia do problema.

    Os vetores usam indices iniciando em zero. A posicao ``k`` identifica
    um tipo de operacao e a posicao ``j`` identifica um pool candidato.
    ``operation_category[k]`` informa a categoria da operacao ``k`` e
    ``category[j]`` informa a categoria do pool candidato ``j``, usadas
    na compatibilidade e na restricao de segregacao entre regioes de SRAM.

    """

    horizon: int  # Quantidade de periodos do horizonte temporal.
    demand: tuple[int, ...]  # Demanda Q_k de cada tipo de operacao.
    duration: tuple[int, ...]  # Duracao L_k de cada tipo de operacao.
    memory: tuple[int, ...]  # Memoria s_k exigida por cada operacao.
    operation_category: tuple[str, ...]  # Categoria g_op(k) de cada tipo de operacao.
    block_size: tuple[int, ...]  # Tamanho c_j de cada bloco de pool candidato.
    region_capacity: tuple[int, ...]  # Capacidade C_b de cada regiao SRAM.
    category: tuple[str, ...]  # Categoria g(j) de cada pool candidato.
    weights: tuple[float, float, float] = (0.6, 0.3, 0.1)  # Pesos de R, M e F.
    max_pools: int | None = None  # Limite opcional P_max de pools instalados.

    @property
    def operations(self) -> range:
        """Retorna os indices dos tipos de operacao."""
        return range(
            len(self.demand)
        )  # Um tipo para cada entrada dos vetores operacionais.

    @property
    def pools(self) -> range:
        """Retorna os indices dos pools candidatos."""
        return range(
            len(self.block_size)
        )  # Um pool candidato para cada entrada de block_size.

    @property
    def regions(self) -> range:
        """Retorna os indices das regioes de SRAM."""
        return range(
            len(self.region_capacity)
        )  # Uma regiao para cada capacidade informada.

    def validate(self) -> None:
        """Verifica dimensoes, dominios e compatibilidade da instancia.

        A validacao evita construir modelos obviamente invalidos, como uma
        operacao sem pool compativel em tamanho e categoria ou uma duracao
        maior que o horizonte. Inconsistencias encontradas geram ``ValueError``.
        """
        # Sem periodos, nenhuma execucao pode ser agendada.
        if type(self.horizon) is not int or self.horizon <= 0:
            raise ValueError("O horizonte deve ser um inteiro positivo.")
        # Os quatro vetores operacionais precisam descrever os mesmos tipos k.
        if (
            len(
                {
                    len(self.demand),
                    len(self.duration),
                    len(self.memory),
                    len(self.operation_category),
                }
            )
            != 1
        ):
            raise ValueError(
                "demand, duration, memory e operation_category devem ter o mesmo tamanho."
            )
        # Pelo menos um pool e uma regiao sao necessarios para empacotar a memoria.
        if not self.block_size or not self.region_capacity:
            raise ValueError("A instancia deve possuir pools e regioes.")
        # Caso haja um limite de pools fornecido, ele deve ser um inteiro nao negativo.
        if self.max_pools is not None and (
            type(self.max_pools) is not int or self.max_pools < 0
        ):
            raise ValueError("max_pools deve ser um inteiro não negativo ou None.")
        # Cada pool precisa ter uma categoria para a segregacao espacial.
        if len(self.category) != len(self.block_size):
            raise ValueError("category deve ter uma entrada por pool.")
        # Contagens, periodos e bytes devem ser inteiros; bool tambem e rejeitado.
        for field_name in (
            "demand",
            "duration",
            "memory",
            "block_size",
            "region_capacity",
        ):
            for index, value in enumerate(getattr(self, field_name)):
                if type(value) is not int:
                    raise ValueError(
                        f"{field_name}[{index}] deve ser um inteiro."
                    )
        # A demanda pode ser zero, mas nunca negativa.
        if any(value < 0 for value in self.demand):
            raise ValueError("As demandas devem ser nao negativas.")
        # Uma operacao precisa ocupar pelo menos um periodo.
        if any(value <= 0 for value in self.duration):
            raise ValueError("As duracoes devem ser positivas.")
        # Tamanhos de memoria e blocos sao grandezas estritamente positivas.
        if any(value <= 0 for value in self.memory + self.block_size):
            raise ValueError("Memorias e tamanhos de bloco devem ser positivos.")
        # Uma regiao sem capacidade nao pode receber nenhum pool.
        if any(value <= 0 for value in self.region_capacity):
            raise ValueError("As capacidades das regioes devem ser positivas.")
        # Essa condicao garante que S_k nao seja vazio.
        if any(length > self.horizon for length in self.duration):
            raise ValueError("Existe uma duracao maior que o horizonte.")
        # Toda operacao deve possuir pelo menos um pool j com c_j >= s_k e g_op(k) == g(j).
        if any(
            not any(
                block >= required and pool_category == op_category
                for block, pool_category in zip(self.block_size, self.category)
            )
            for required, op_category in zip(self.memory, self.operation_category)
        ):
            raise ValueError(
                "Existe uma operacao sem pool compativel em tamanho e categoria."
            )
        # Os pesos da funcao objetivo devem ser tres numeros nao negativos.
        if len(self.weights) != 3:
            raise ValueError("weights deve ser um vetor de tres pesos nao negativos.")
        # A funcao objetivo usa uma combinacao convexa de criterios.
        if abs(sum(self.weights) - 1.0) > 1e-9:
            raise ValueError("Os pesos da funcao objetivo devem somar 1.")
        # Reserva tem prioridade sobre memoria, que tem prioridade sobre fragmentacao.
        if not self.weights[0] > self.weights[1] > self.weights[2] >= 0:
            raise ValueError(
                "Os pesos devem satisfazer lambda_R > lambda_M > lambda_F."
            )


def model_parameters(instance: Instance) -> dict[str, Any]:
    """Calcula parametros derivados antes da construcao do modelo.

    Retorna ``compatible[k, j]`` (equivalente a $a_{kj}$),
    ``max_blocks[j, b]`` (equivalente a $U_{jb}$), os inicios admissiveis
    de cada operacao e os denominadores usados na normalizacao de $R$, $M$
    e $F$.
    """
    # Nenhum modelo deve ser criado antes da validacao da instancia.
    instance.validate()
    # a[k,j] vale 1 quando o pool j atende simultaneamente a memoria e a categoria de k.
    compatible = {
        (operation, pool): int(
            instance.block_size[pool] >= instance.memory[operation]
            and instance.operation_category[operation] == instance.category[pool]
        )
        for operation in instance.operations
        for pool in instance.pools
    }
    # U[j,b] e o maximo de blocos j que cabe na regiao b.
    max_blocks = {
        (pool, region): instance.region_capacity[region] // instance.block_size[pool]
        for pool in instance.pools
        for region in instance.regions
    }
    # S_k contem todos os inicios que permitem terminar antes de H.
    starts = {
        operation: range(instance.horizon - instance.duration[operation] + 1)
        for operation in instance.operations
    }
    # Os tres denominadores colocam os criterios em escalas comparaveis.
    return {
        "compatible": compatible,
        "max_blocks": max_blocks,
        "starts": starts,
        "R_bar": max(
            1, sum(instance.region_capacity)
        ),  # Limite superior simples para R.
        "M_bar": max(
            1, sum(instance.region_capacity)
        ),  # Limite superior simples para M.
        "F_bar": max(
            1,
            sum(
                demand * (max(instance.block_size) - required)
                for demand, required in zip(instance.demand, instance.memory)
            ),
        ),
    }


def objective_expressions(
    instance: Instance, variables: dict[str, Any], parameters: dict[str, Any]
):
    """Cria as expressoes dos tres criterios e da funcao objetivo.

    A expressao $R$ mede a capacidade total das regioes ativadas, $M$ mede
    os bytes ocupados pelos pools e $F$ mede a fragmentacao interna. A
    funcao retornada e a soma ponderada normalizada desses criterios.
    ``variables`` pode conter objetos de Gurobi ou de SCIP, pois ambos
    suportam operacoes lineares sobre suas variaveis.
    """
    # Recupera apenas as variaveis que aparecem nos criterios R, M e F.
    x = variables["x"]
    blocks_region = variables["blocks_region"]
    used_region = variables["used_region"]
    # Capacidade total das regioes selecionadas: R = sum_b C_b y_b.
    R = sum(
        instance.region_capacity[region] * used_region[region]
        for region in instance.regions
    )
    # Memoria efetivamente ocupada pelos blocos instalados: M = sum_j,b c_j n_jb.
    M = sum(
        instance.block_size[pool] * blocks_region[pool, region]
        for pool in instance.pools
        for region in instance.regions
    )
    # Fragmentacao total: demanda vezes a sobra de cada bloco escolhido.
    F = sum(
        instance.demand[operation]
        * (instance.block_size[pool] - instance.memory[operation])
        * x[operation, pool]
        for operation in instance.operations
        for pool in instance.pools
    )
    # A soma ponderada e a funcao realmente minimizada pelos dois solvers.
    weights = instance.weights
    objective = (
        weights[0] * R / parameters["R_bar"]
        + weights[1] * M / parameters["M_bar"]
        + weights[2] * F / parameters["F_bar"]
    )
    return R, M, F, objective


def validate_time_limit(time_limit: float | None) -> None:
    """Valida o limite opcional de tempo de execucao em segundos."""
    if time_limit is not None and (
        isinstance(time_limit, bool)
        or not isinstance(time_limit, (int, float))
        or not math.isfinite(time_limit)
        or time_limit <= 0
        or time_limit > 1e20
    ):
        raise ValueError("time_limit deve ser um numero positivo finito ou None.")


def gurobi_value(expression: Any) -> float:
    """Converte uma expressao avaliada pelo Gurobi para ``float``."""
    value_method = getattr(expression, "getValue", None)
    return float(value_method()) if value_method is not None else float(expression)


def scip_value(model: Any, solution: Any, expression: Any) -> float:
    """Converte uma expressao avaliada pelo SCIP na solucao fornecida para ``float``."""
    if isinstance(expression, (int, float)):
        return float(expression)
    return float(model.getSolVal(solution, expression))
