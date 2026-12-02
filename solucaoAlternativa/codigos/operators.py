"""Operadores geneticos particionados por categoria para o Algoritmo Genetico."""

from __future__ import annotations

from collections import Counter
import random

from .representation import EvalContext, Individuo


def order_crossover_unico(p1: list[int], p2: list[int], rng: random.Random) -> list[int]:
    """Order Crossover (OX1) para permutacoes sem repeticao."""
    n = len(p1)
    if n <= 2:
        return list(p1)

    a, b = sorted(rng.sample(range(n), 2))
    filho: list[int] = [-1] * n
    fatia = p1[a : b + 1]
    filho[a : b + 1] = fatia
    usados = set(fatia)

    idx = (b + 1) % n
    start_p2 = (b + 1) % n
    for offset in range(n):
        gene = p2[(start_p2 + offset) % n]
        if gene not in usados:
            filho[idx] = gene
            usados.add(gene)
            idx = (idx + 1) % n
    return filho


def order_crossover_multiset(
    p1: list[int],
    p2: list[int],
    rng: random.Random,
    demands: list[int] | None = None,
) -> list[int]:
    """Order Crossover adaptado para permutacoes com repeticao (demandas)."""
    n = len(p1)
    if n <= 2:
        return list(p1)

    a, b = sorted(rng.sample(range(n), 2))
    filho: list[int] = [-1] * n
    fatia = p1[a : b + 1]
    filho[a : b + 1] = fatia

    idx = (b + 1) % n
    start_p2 = (b + 1) % n

    if demands is not None:
        faltantes = demands[:]
        for gene in fatia:
            faltantes[gene] -= 1
        for offset in range(n):
            gene = p2[(start_p2 + offset) % n]
            if faltantes[gene] > 0:
                filho[idx] = gene
                faltantes[gene] -= 1
                idx = (idx + 1) % n
        return filho

    faltantes_map = Counter(p1) - Counter(fatia)
    for offset in range(n):
        gene = p2[(start_p2 + offset) % n]
        if faltantes_map[gene] > 0:
            filho[idx] = gene
            faltantes_map[gene] -= 1
            idx = (idx + 1) % n
    return filho


def _crossover_pool_uniforme(
    p1_pool: list[int], p2_pool: list[int], rng: random.Random
) -> tuple[list[int], list[int]]:
    """Crossover uniforme gene a gene para ``pool_chromo``."""
    f1_pool: list[int] = []
    f2_pool: list[int] = []
    for g1, g2 in zip(p1_pool, p2_pool):
        if rng.random() < 0.5:
            f1_pool.append(g1)
            f2_pool.append(g2)
        else:
            f1_pool.append(g2)
            f2_pool.append(g1)
    return f1_pool, f2_pool


def cruzar_individuos(
    pai1: Individuo,
    pai2: Individuo,
    rng: random.Random,
    ctx: EvalContext | None = None,
) -> tuple[Individuo, Individuo]:
    """Recombina os tres cromossomos alternando bloco por categoria e uniforme."""
    p1_pool = pai1.pool_chromo
    p2_pool = pai2.pool_chromo

    if ctx is not None and len(ctx.categorias_lista) > 1 and rng.random() < 0.5:
        f1_pool = list(p1_pool)
        f2_pool = list(p2_pool)
        for cat in ctx.categorias_lista:
            if rng.random() < 0.5:
                for op in ctx.ops_por_categoria[cat]:
                    f1_pool[op], f2_pool[op] = p2_pool[op], p1_pool[op]
    else:
        f1_pool, f2_pool = _crossover_pool_uniforme(p1_pool, p2_pool, rng)

    demands = ctx.demands if ctx is not None else None
    f1_ops = order_crossover_multiset(pai1.ops_order_chromo, pai2.ops_order_chromo, rng, demands)
    f2_ops = order_crossover_multiset(pai2.ops_order_chromo, pai1.ops_order_chromo, rng, demands)

    f1_order = order_crossover_unico(pai1.pool_order_chromo, pai2.pool_order_chromo, rng)
    f2_order = order_crossover_unico(pai2.pool_order_chromo, pai1.pool_order_chromo, rng)

    return (
        Individuo(pool_chromo=f1_pool, ops_order_chromo=f1_ops, pool_order_chromo=f1_order),
        Individuo(pool_chromo=f2_pool, ops_order_chromo=f2_ops, pool_order_chromo=f2_order),
    )


def cruzar_individuos_uniforme(
    pai1: Individuo,
    pai2: Individuo,
    rng: random.Random,
    ctx: EvalContext | None = None,
) -> tuple[Individuo, Individuo]:
    """Recombina os tres cromossomos com crossover uniforme em ``pool_chromo`` e OX1."""
    f1_pool, f2_pool = _crossover_pool_uniforme(pai1.pool_chromo, pai2.pool_chromo, rng)

    demands = ctx.demands if ctx is not None else None
    f1_ops = order_crossover_multiset(pai1.ops_order_chromo, pai2.ops_order_chromo, rng, demands)
    f2_ops = order_crossover_multiset(pai2.ops_order_chromo, pai1.ops_order_chromo, rng, demands)

    f1_order = order_crossover_unico(pai1.pool_order_chromo, pai2.pool_order_chromo, rng)
    f2_order = order_crossover_unico(pai2.pool_order_chromo, pai1.pool_order_chromo, rng)

    return (
        Individuo(pool_chromo=f1_pool, ops_order_chromo=f1_ops, pool_order_chromo=f1_order),
        Individuo(pool_chromo=f2_pool, ops_order_chromo=f2_ops, pool_order_chromo=f2_order),
    )


def mutar_individuo(
    ind: Individuo,
    pools_validos: list[list[int]],
    rng: random.Random,
    ctx: EvalContext | None = None,
    *,
    prob_classes: float = 0.55,
    prob_temporal: float = 0.60,
    prob_espacial: float = 0.45,
) -> None:
    """Aplica mutacao in-place com consolidacao de pools e foco intra-categoria."""
    pool_chromo = ind.pool_chromo
    if pool_chromo and rng.random() < prob_classes:
        op_idx = rng.randrange(len(pool_chromo))
        opcoes = pools_validos[op_idx]
        if len(opcoes) > 1:
            atual = pool_chromo[op_idx]
            ativos = {p for p in pool_chromo if p != atual}
            ativos_compativeis = [p for p in opcoes if p in ativos]
            if ativos_compativeis and rng.random() < 0.60:
                pool_chromo[op_idx] = rng.choice(ativos_compativeis)
            else:
                candidatos = [p for p in opcoes if p != atual]
                pool_chromo[op_idx] = rng.choice(candidatos)

    ops_order = ind.ops_order_chromo
    n_demandas = len(ops_order)
    if n_demandas >= 2 and rng.random() < prob_temporal:
        if ctx is not None and ctx.categorias_mutaveis_ops:
            cat = rng.choice(ctx.categorias_mutaveis_ops)
            op_cats = ctx.op_cats
            indices_cat = [pos for pos, op in enumerate(ops_order) if op_cats[op] == cat]
            p1 = rng.choice(indices_cat)
            op1 = ops_order[p1]
            distintos = [pos for pos in indices_cat if ops_order[pos] != op1]
            p2 = rng.choice(distintos)
            if p1 > p2:
                p1, p2 = p2, p1
            if rng.random() < 0.5:
                ops_order[p1], ops_order[p2] = ops_order[p2], ops_order[p1]
            else:
                sub_pos = [pos for pos in indices_cat if p1 <= pos <= p2]
                for left, right in zip(sub_pos, reversed(sub_pos)):
                    if left >= right:
                        break
                    ops_order[left], ops_order[right] = ops_order[right], ops_order[left]
        else:
            i, j = sorted(rng.sample(range(n_demandas), 2))
            if rng.random() < 0.5:
                ops_order[i], ops_order[j] = ops_order[j], ops_order[i]
            else:
                ops_order[i : j + 1] = reversed(ops_order[i : j + 1])

    pool_order = ind.pool_order_chromo
    n_pools = len(pool_order)
    if n_pools >= 2 and rng.random() < prob_espacial:
        i, j = sorted(rng.sample(range(n_pools), 2))
        if rng.random() < 0.5:
            pool_order[i], pool_order[j] = pool_order[j], pool_order[i]
        else:
            pool_order[i : j + 1] = reversed(pool_order[i : j + 1])

    ind.fitness = None


def mutar_individuo_simples(
    ind: Individuo,
    pools_validos: list[list[int]],
    rng: random.Random,
    ctx: EvalContext | None = None,
    *,
    prob_classes: float = 0.50,
    prob_temporal: float = 0.60,
    prob_espacial: float = 0.50,
) -> None:
    """Aplica mutacao in-place simples sem vies de consolidacao ou particionamento."""
    del ctx
    if ind.pool_chromo and rng.random() < prob_classes:
        op_idx = rng.randrange(len(ind.pool_chromo))
        opcoes = pools_validos[op_idx]
        if len(opcoes) > 1:
            atual = ind.pool_chromo[op_idx]
            candidatos = [p for p in opcoes if p != atual]
            ind.pool_chromo[op_idx] = rng.choice(candidatos)

    n_demandas = len(ind.ops_order_chromo)
    if n_demandas >= 2 and rng.random() < prob_temporal:
        i, j = sorted(rng.sample(range(n_demandas), 2))
        if rng.random() < 0.5:
            ind.ops_order_chromo[i], ind.ops_order_chromo[j] = (
                ind.ops_order_chromo[j],
                ind.ops_order_chromo[i],
            )
        else:
            ind.ops_order_chromo[i : j + 1] = reversed(ind.ops_order_chromo[i : j + 1])

    n_pools = len(ind.pool_order_chromo)
    if n_pools >= 2 and rng.random() < prob_espacial:
        i, j = sorted(rng.sample(range(n_pools), 2))
        if rng.random() < 0.5:
            ind.pool_order_chromo[i], ind.pool_order_chromo[j] = (
                ind.pool_order_chromo[j],
                ind.pool_order_chromo[i],
            )
        else:
            ind.pool_order_chromo[i : j + 1] = reversed(ind.pool_order_chromo[i : j + 1])

    ind.fitness = None


def selecao_torneio(populacao: list[Individuo], rng: random.Random, k: int = 3) -> Individuo:
    """Seleciona o individuo de menor fitness entre ``k`` candidatos sorteados."""
    candidatos = rng.sample(populacao, min(k, len(populacao)))
    return min(candidatos, key=lambda ind: ind.fitness if ind.fitness is not None else float("inf"))


def substituir_populacao(
    populacao: list[Individuo],
    nova_prole: list[Individuo],
    n_elite: int,
    n_piores_mantidos: int,
) -> list[Individuo]:
    """Combina elites e piores da populacao ordenada com a nova prole sem clonar."""
    elite = populacao[:n_elite]
    piores_diversidade = populacao[-n_piores_mantidos:] if n_piores_mantidos > 0 else []
    return elite + nova_prole + piores_diversidade
