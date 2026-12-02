"""Representacao cromossomica, contexto pre-computado, inicializacao e validacao.

Codificacao indireta em tres cromossomos complementares:
1. ``pool_chromo``: mapeamento ``op -> pool`` compativel para cada tipo k.
2. ``ops_order_chromo``: permutacao com repeticao contendo Q_k copias de cada k.
3. ``pool_order_chromo``: permutacao dos indices de pools para alocacao espacial.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
import random
from typing import Any

from .model import Instance


@dataclass
class Individuo:
    """Representacao indireta de uma solucao candidata no Algoritmo Genetico."""

    pool_chromo: list[int]
    ops_order_chromo: list[int]
    pool_order_chromo: list[int]
    fitness: float | None = None
    R: float | None = None
    M: float | None = None
    F: float | None = None
    factivel: bool = False

    def clonar(self) -> Individuo:
        """Retorna uma copia independente do individuo."""
        return Individuo(
            pool_chromo=list(self.pool_chromo),
            ops_order_chromo=list(self.ops_order_chromo),
            pool_order_chromo=list(self.pool_order_chromo),
            fitness=self.fitness,
            R=self.R,
            M=self.M,
            F=self.F,
            factivel=self.factivel,
        )


@dataclass
class EvalContext:
    """Tabelas pre-computadas indexadas por inteiros para avaliacao e operadores."""

    num_ops: int
    num_pools: int
    num_regions: int
    horizon: int
    demands: list[int]
    durations: list[int]
    max_starts: list[int]
    block_sizes: tuple[int, ...]
    reg_caps: tuple[int, ...]
    max_reg_cap: int
    pool_cats: tuple[str, ...]
    op_cats: tuple[str, ...]
    max_pools: int | None
    pools_validos: list[list[int]]
    ops_por_categoria: dict[str, list[int]]
    categorias_lista: list[str]
    categorias_mutaveis_ops: list[str]
    max_blocks_mat: list[list[int]]
    frag_table: list[list[int]]
    wR: float
    wM: float
    wF: float
    M_bar: float
    zeros_h: list[int]
    demandas_base: list[int]
    pool_indices: list[int]
    sched_cache: dict[tuple[int, ...], int] = field(default_factory=dict)


def build_eval_context(instance: Instance, parameters: dict[str, Any]) -> EvalContext:
    """Pre-computa tabelas auxiliares da instancia para acelerar o ciclo evolutivo."""
    num_ops = len(instance.demand)
    num_pools = len(instance.block_size)
    num_regions = len(instance.region_capacity)
    horizon = instance.horizon

    demands = list(instance.demand)
    durations = list(instance.duration)
    max_starts = [horizon - d for d in durations]
    block_sizes = instance.block_size
    reg_caps = instance.region_capacity
    max_reg_cap = max(reg_caps)
    pool_cats = instance.category
    op_cats = instance.operation_category
    compatible = parameters["compatible"]

    pools_validos = [
        sorted(
            (pool for pool in range(num_pools) if compatible[op, pool] == 1),
            key=lambda pool: block_sizes[pool],
        )
        for op in range(num_ops)
    ]

    ops_por_categoria: dict[str, list[int]] = {}
    for op in range(num_ops):
        cat = op_cats[op]
        ops_por_categoria.setdefault(cat, []).append(op)

    categorias_lista = list(ops_por_categoria.keys())
    categorias_mutaveis_ops = [
        cat
        for cat, ops in ops_por_categoria.items()
        if sum(1 for op in ops if demands[op] > 0) >= 2
    ]

    max_blocks = parameters["max_blocks"]
    max_blocks_mat = [
        [max_blocks[j, b] for b in range(num_regions)]
        for j in range(num_pools)
    ]
    frag_table = [
        [demands[op] * (block_sizes[j] - instance.memory[op]) for j in range(num_pools)]
        for op in range(num_ops)
    ]

    demandas_base: list[int] = []
    for op, q in enumerate(demands):
        demandas_base.extend([op] * q)
    pool_indices = list(range(num_pools))

    weights = instance.weights
    return EvalContext(
        num_ops=num_ops,
        num_pools=num_pools,
        num_regions=num_regions,
        horizon=horizon,
        demands=demands,
        durations=durations,
        max_starts=max_starts,
        block_sizes=block_sizes,
        reg_caps=reg_caps,
        max_reg_cap=max_reg_cap,
        pool_cats=pool_cats,
        op_cats=op_cats,
        max_pools=instance.max_pools,
        pools_validos=pools_validos,
        ops_por_categoria=ops_por_categoria,
        categorias_lista=categorias_lista,
        categorias_mutaveis_ops=categorias_mutaveis_ops,
        max_blocks_mat=max_blocks_mat,
        frag_table=frag_table,
        wR=weights[0] / parameters["R_bar"],
        wM=weights[1] / parameters["M_bar"],
        wF=weights[2] / parameters["F_bar"],
        M_bar=float(parameters["M_bar"]),
        zeros_h=[0] * horizon,
        demandas_base=demandas_base,
        pool_indices=pool_indices,
    )


def _consolidate_category_pools(
    instance: Instance,
    pools_validos: list[list[int]],
    rng: random.Random,
    ops_por_categoria: dict[str, list[int]] | None = None,
) -> list[int]:
    """Atribui pools priorizando consolidacao por categoria para auxiliar ``max_pools``."""
    num_ops = len(instance.demand)
    chromo = [0] * num_ops
    if ops_por_categoria is None:
        ops_por_categoria = {}
        for op in range(num_ops):
            ops_por_categoria.setdefault(instance.operation_category[op], []).append(op)

    for cat, ops in ops_por_categoria.items():
        max_mem = max(instance.memory[op] for op in ops)
        common_pools = [
            j
            for j in instance.pools
            if instance.category[j] == cat and instance.block_size[j] >= max_mem
        ]
        if common_pools:
            chosen = min(common_pools, key=lambda j: instance.block_size[j])
            if rng.random() < 0.5 and len(common_pools) > 1:
                chosen = rng.choice(common_pools)
            for op in ops:
                chromo[op] = chosen
        else:
            for op in ops:
                chromo[op] = pools_validos[op][-1] if rng.random() < 0.5 else pools_validos[op][0]
    return chromo


def _extract_init_structures(
    instance: Instance,
    compatible: dict[tuple[int, int], int],
    ctx: EvalContext | None,
) -> tuple[list[list[int]], list[int], list[int], dict[str, list[int]] | None]:
    """Extrai listas base de inicializacao a partir de ``ctx`` ou da instancia."""
    if ctx is not None:
        return ctx.pools_validos, ctx.demandas_base, ctx.pool_indices, ctx.ops_por_categoria

    num_pools = len(instance.block_size)
    pools_validos = [
        sorted(
            (pool for pool in instance.pools if compatible[op, pool] == 1),
            key=lambda pool: instance.block_size[pool],
        )
        for op in instance.operations
    ]
    demandas_base: list[int] = []
    for op in instance.operations:
        demandas_base.extend([op] * instance.demand[op])
    return pools_validos, demandas_base, list(range(num_pools)), None


def criar_populacao(
    instance: Instance,
    pop_size: int,
    rng: random.Random,
    compatible: dict[tuple[int, int], int],
    ctx: EvalContext | None = None,
) -> list[Individuo]:
    """Gera a populacao inicial hibrida (80% aleatoria compativel, 20% guiada)."""
    pools_validos, demandas_base, pool_indices, ops_por_categoria = _extract_init_structures(
        instance, compatible, ctx
    )
    total_demandas = len(demandas_base)
    num_pools = len(pool_indices)

    n_consolidados = pop_size // 5 if pop_size >= 5 else 0
    n_menor_bloco = n_consolidados // 2

    populacao: list[Individuo] = []
    for idx in range(pop_size):
        if idx < n_menor_bloco:
            pool_chromo = [opcoes[0] for opcoes in pools_validos]
        elif idx < n_consolidados:
            pool_chromo = _consolidate_category_pools(
                instance, pools_validos, rng, ops_por_categoria
            )
        else:
            pool_chromo = [rng.choice(opcoes) for opcoes in pools_validos]

        ops_order_chromo = rng.sample(demandas_base, total_demandas)
        pool_order_chromo = rng.sample(pool_indices, num_pools)
        populacao.append(
            Individuo(
                pool_chromo=pool_chromo,
                ops_order_chromo=ops_order_chromo,
                pool_order_chromo=pool_order_chromo,
            )
        )
    return populacao


def criar_populacao_aleatoria(
    instance: Instance,
    pop_size: int,
    rng: random.Random,
    compatible: dict[tuple[int, int], int],
    ctx: EvalContext | None = None,
) -> list[Individuo]:
    """Gera a populacao inicial apenas por amostragem aleatoria uniforme."""
    pools_validos, demandas_base, pool_indices, _ = _extract_init_structures(
        instance, compatible, ctx
    )
    total_demandas = len(demandas_base)
    num_pools = len(pool_indices)

    populacao: list[Individuo] = []
    for _ in range(pop_size):
        pool_chromo = [rng.choice(opcoes) for opcoes in pools_validos]
        ops_order_chromo = rng.sample(demandas_base, total_demandas)
        pool_order_chromo = rng.sample(pool_indices, num_pools)
        populacao.append(
            Individuo(
                pool_chromo=pool_chromo,
                ops_order_chromo=ops_order_chromo,
                pool_order_chromo=pool_order_chromo,
            )
        )
    return populacao


def validar_populacao(
    populacao: list[Individuo],
    instance: Instance,
    compatible: dict[tuple[int, int], int],
) -> None:
    """Valida invariantes estruturais de todos os individuos da populacao."""
    num_ops = len(instance.operations)
    num_pools = len(instance.pools)

    contagem_esperada = Counter(
        {op: instance.demand[op] for op in instance.operations if instance.demand[op] > 0}
    )
    total_demandas_esperado = sum(contagem_esperada.values())
    pools_esperados = set(instance.pools)

    assert len(populacao) > 0, "População vazia"

    for idx, ind in enumerate(populacao):
        assert len(ind.pool_chromo) == num_ops, f"Ind {idx}: pool_chromo com tamanho inválido"
        assert len(ind.ops_order_chromo) == total_demandas_esperado, (
            f"Ind {idx}: ops_order_chromo com tamanho inválido ({len(ind.ops_order_chromo)} != {total_demandas_esperado})"
        )
        assert len(ind.pool_order_chromo) == num_pools, f"Ind {idx}: pool_order_chromo com tamanho inválido"

        for op, pool in enumerate(ind.pool_chromo):
            assert compatible[op, pool] == 1, (
                f"Ind {idx}: operação {op} recebeu um pool incompatível {pool}"
            )

        assert Counter(ind.ops_order_chromo) == contagem_esperada, (
            f"Ind {idx}: contagem de demandas inválida em ops_order_chromo"
        )

        assert set(ind.pool_order_chromo) == pools_esperados, (
            f"Ind {idx}: pool_order_chromo não é uma permutação válida dos pools"
        )
