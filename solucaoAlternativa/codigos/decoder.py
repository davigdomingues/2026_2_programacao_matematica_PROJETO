"""Decodificador construtivo em duas etapas, avaliacao rapida e inspecao.

Transforma o genotipo ``(pool_chromo, ops_order_chromo, pool_order_chromo)``
nas grandezas do modelo matematico (R, M, F) por meio de duas etapas:
1. Escalonamento temporal por pool com poda antecipada e cache de sequencias.
2. Alocacao espacial segregada por categoria (Best-Fit ou First-Fit).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from .model import Instance, objective_expressions
from .representation import EvalContext, Individuo, build_eval_context

# Limite de entradas do cache temporal por sequencia de pool para conter memoria.
_MAX_SCHED_CACHE = 32768
# Constantes da penalidade composta Phi.
_PENALIDADE_BASE = 2.0
_PESO_DEFICIT_MEM = 10.0
_PESO_DEFICIT_POOLS = 2.0


def _schedule_pool_peak(seq: list[int], ctx: EvalContext) -> int:
    """Calcula o pico de blocos simultaneos para a sequencia de um pool."""
    occ_p = ctx.zeros_h[:]
    durations = ctx.durations
    max_starts = ctx.max_starts
    bp = 0

    for idx_o, op in enumerate(seq):
        dur = durations[op]
        if idx_o == 0:
            for p in range(dur):
                occ_p[p] = 1
            bp = 1
            continue

        ms = max_starts[op]
        melhor_t = 0
        mp = max(occ_p[:dur])
        if mp > 0:
            for t in range(1, ms + 1):
                wmax = 0
                for p in range(t, t + dur):
                    v = occ_p[p]
                    if v >= mp:
                        wmax = mp
                        break
                    if v > wmax:
                        wmax = v
                if wmax < mp:
                    mp = wmax
                    melhor_t = t
                    if mp == 0:
                        break

        novo_pico = mp + 1
        if novo_pico > bp:
            bp = novo_pico
        for p in range(melhor_t, melhor_t + dur):
            occ_p[p] += 1

    return bp


def _select_region_best_fit(
    cat_p: str,
    n_j: int,
    mem_nec: int,
    cat_rem_total: int,
    mb_pool: list[int],
    cat_regiao: list[str | None],
    capac_restante: list[int],
    num_regions: int,
    max_reg_cap: int,
) -> int | None:
    """Seleciona a regiao de SRAM via Best-Fit segregado em tres niveis."""
    reg_esc: int | None = None
    best_rem = max_reg_cap + 1

    # 1. Reaproveita regiao ja atribuida a mesma categoria com menor folga suficiente.
    for b in range(num_regions):
        if cat_regiao[b] == cat_p and n_j <= mb_pool[b]:
            rem = capac_restante[b]
            if mem_nec <= rem < best_rem:
                best_rem = rem
                reg_esc = b
    if reg_esc is not None:
        return reg_esc

    # 2. Abre a menor regiao vazia capaz de consolidar toda a carga restante da categoria.
    for b in range(num_regions):
        if cat_regiao[b] is None and n_j <= mb_pool[b]:
            rem = capac_restante[b]
            if cat_rem_total <= rem < best_rem:
                best_rem = rem
                reg_esc = b
    if reg_esc is not None:
        return reg_esc

    # 3. Caso contrario, abre a menor regiao vazia suficiente para este pool.
    for b in range(num_regions):
        if cat_regiao[b] is None and n_j <= mb_pool[b]:
            rem = capac_restante[b]
            if mem_nec <= rem < best_rem:
                best_rem = rem
                reg_esc = b
    return reg_esc


def _select_region_first_fit(
    cat_p: str,
    n_j: int,
    mem_nec: int,
    mb_pool: list[int],
    cat_regiao: list[str | None],
    capac_restante: list[int],
    num_regions: int,
) -> int | None:
    """Seleciona a primeira regiao de SRAM compativel (First-Fit segregado)."""
    for b in range(num_regions):
        if cat_regiao[b] == cat_p and n_j <= mb_pool[b] and capac_restante[b] >= mem_nec:
            return b
    for b in range(num_regions):
        if cat_regiao[b] is None and n_j <= mb_pool[b] and capac_restante[b] >= mem_nec:
            return b
    return None


def decodificar_temporal(
    ind: Individuo,
    instance: Instance,
    parameters: dict[str, Any],
    ctx: EvalContext | None = None,
) -> tuple[list[list[int]], dict[int, list[tuple[int, int, int]]], list[int]]:
    """Retorna ocupacao por periodo, cronograma por pool e picos de blocos."""
    if ctx is None:
        ctx = build_eval_context(instance, parameters)

    num_pools = ctx.num_pools
    durations = ctx.durations
    max_starts = ctx.max_starts
    ocupacao = [ctx.zeros_h[:] for _ in range(num_pools)]
    cronograma: dict[int, list[tuple[int, int, int]]] = {j: [] for j in range(num_pools)}
    pool_chromo = ind.pool_chromo

    for op in ind.ops_order_chromo:
        pool = pool_chromo[op]
        dur = durations[op]
        occ_p = ocupacao[pool]
        ms = max_starts[op]

        melhor_t = 0
        mp = max(occ_p[:dur])
        if mp > 0:
            for t in range(1, ms + 1):
                wmax = 0
                for p in range(t, t + dur):
                    v = occ_p[p]
                    if v >= mp:
                        wmax = mp
                        break
                    if v > wmax:
                        wmax = v
                if wmax < mp:
                    mp = wmax
                    melhor_t = t
                    if mp == 0:
                        break
        for periodo in range(melhor_t, melhor_t + dur):
            occ_p[periodo] += 1
        cronograma[pool].append((op, melhor_t, melhor_t + dur))

    blocks = [max(ocupacao[j]) for j in range(num_pools)]
    return ocupacao, cronograma, blocks


def best_fit(
    ind: Individuo,
    instance: Instance,
    parameters: dict[str, Any],
    blocks: list[int],
    ctx: EvalContext | None = None,
) -> tuple[list[list[tuple[int, int, int]]], list[str | None], list[int], float]:
    """Empacotamento espacial Best-Fit segregado em tres niveis de prioridade."""
    if ctx is None:
        ctx = build_eval_context(instance, parameters)

    num_pools = ctx.num_pools
    num_regions = ctx.num_regions
    block_sizes = ctx.block_sizes
    pool_cats = ctx.pool_cats
    max_blocks_mat = ctx.max_blocks_mat
    max_reg_cap = ctx.max_reg_cap

    cat_rem: dict[str, int] = {}
    for pool in range(num_pools):
        n_j = blocks[pool]
        if n_j > 0:
            cat_p = pool_cats[pool]
            cat_rem[cat_p] = cat_rem.get(cat_p, 0) + block_sizes[pool] * n_j

    capac_restante = list(ctx.reg_caps)
    cat_regiao: list[str | None] = [None] * num_regions
    pools_na_regiao: list[list[tuple[int, int, int]]] = [[] for _ in range(num_regions)]
    deficit_mem = 0

    for pool in ind.pool_order_chromo:
        n_j = blocks[pool]
        if n_j == 0:
            continue

        mem_nec = block_sizes[pool] * n_j
        cat_p = pool_cats[pool]
        reg_esc = _select_region_best_fit(
            cat_p=cat_p,
            n_j=n_j,
            mem_nec=mem_nec,
            cat_rem_total=cat_rem[cat_p],
            mb_pool=max_blocks_mat[pool],
            cat_regiao=cat_regiao,
            capac_restante=capac_restante,
            num_regions=num_regions,
            max_reg_cap=max_reg_cap,
        )
        if reg_esc is not None:
            pools_na_regiao[reg_esc].append((pool, n_j, mem_nec))
            cat_regiao[reg_esc] = cat_p
            capac_restante[reg_esc] -= mem_nec
            cat_rem[cat_p] -= mem_nec
        else:
            deficit_mem += mem_nec

    return pools_na_regiao, cat_regiao, capac_restante, float(deficit_mem)


def first_fit(
    ind: Individuo,
    instance: Instance,
    parameters: dict[str, Any],
    blocks: list[int],
    ctx: EvalContext | None = None,
) -> tuple[list[list[tuple[int, int, int]]], list[str | None], list[int], float]:
    """Empacotamento espacial First-Fit segregado por categoria."""
    if ctx is None:
        ctx = build_eval_context(instance, parameters)

    num_regions = ctx.num_regions
    block_sizes = ctx.block_sizes
    pool_cats = ctx.pool_cats
    max_blocks_mat = ctx.max_blocks_mat
    max_reg_cap = ctx.max_reg_cap

    capac_restante = list(ctx.reg_caps)
    cat_regiao: list[str | None] = [None] * num_regions
    pools_na_regiao: list[list[tuple[int, int, int]]] = [[] for _ in range(num_regions)]
    penalidade_inviabilidade = 0.0

    for pool in ind.pool_order_chromo:
        n_j = blocks[pool]
        if n_j == 0:
            continue

        mem_nec = block_sizes[pool] * n_j
        cat_p = pool_cats[pool]
        reg_esc = _select_region_first_fit(
            cat_p=cat_p,
            n_j=n_j,
            mem_nec=mem_nec,
            mb_pool=max_blocks_mat[pool],
            cat_regiao=cat_regiao,
            capac_restante=capac_restante,
            num_regions=num_regions,
        )
        if reg_esc is not None:
            pools_na_regiao[reg_esc].append((pool, n_j, mem_nec))
            cat_regiao[reg_esc] = cat_p
            capac_restante[reg_esc] -= mem_nec
        else:
            penalidade_inviabilidade += 10.0 + (mem_nec / max_reg_cap)

    return pools_na_regiao, cat_regiao, capac_restante, penalidade_inviabilidade


def _compute_objective_from_layout(
    ind: Individuo,
    pools_na_regiao: list[list[tuple[int, int, int]]],
    cat_regiao: list[str | None],
    ctx: EvalContext,
) -> tuple[int, int, int, float]:
    """Calcula R, M, F e o objetivo normalizado sem alocar dicionarios densos."""
    reg_caps = ctx.reg_caps
    R_val = 0
    M_val = 0
    for b, pools in enumerate(pools_na_regiao):
        if cat_regiao[b] is not None:
            R_val += reg_caps[b]
        for _, _, mem in pools:
            M_val += mem

    frag_table = ctx.frag_table
    F_val = 0
    for op, pool in enumerate(ind.pool_chromo):
        F_val += frag_table[op][pool]

    objetivo = ctx.wR * R_val + ctx.wM * M_val + ctx.wF * F_val
    return R_val, M_val, F_val, objetivo


def calcular_fitness(
    ind: Individuo,
    instance: Instance,
    parameters: dict[str, Any],
    pools_na_regiao: list[list[tuple[int, int, int]]],
    cat_regiao: list[str | None],
    deficit_mem: float,
    ctx: EvalContext | None = None,
    blocks: list[int] | None = None,
) -> float:
    """Calcula R, M, F e aplica penalidade progressiva composta Phi."""
    if ctx is None:
        ctx = build_eval_context(instance, parameters)

    R_val, M_val, F_val, objetivo = _compute_objective_from_layout(
        ind, pools_na_regiao, cat_regiao, ctx
    )
    if blocks is not None:
        pools_ativos = sum(1 for n_j in blocks if n_j > 0)
    else:
        pools_ativos = len(set(ind.pool_chromo))

    deficit_pools = (
        max(0, pools_ativos - ctx.max_pools)
        if ctx.max_pools is not None
        else 0
    )
    if deficit_mem > 0 or deficit_pools > 0:
        penalidade = (
            _PENALIDADE_BASE
            + _PESO_DEFICIT_MEM * (deficit_mem / ctx.M_bar)
            + _PESO_DEFICIT_POOLS * deficit_pools
        )
    else:
        penalidade = 0.0

    ind.R = float(R_val)
    ind.M = float(M_val)
    ind.F = float(F_val)
    ind.factivel = penalidade == 0.0
    ind.fitness = float(objetivo) + penalidade
    return ind.fitness


def calcular_fitness_pools_exigidos(
    ind: Individuo,
    instance: Instance,
    parameters: dict[str, Any],
    pools_na_regiao: list[list[tuple[int, int, int]]],
    cat_regiao: list[str | None],
    penalidade_inviabilidade: float,
    ctx: EvalContext | None = None,
) -> float:
    """Calcula R, M, F com penalidade baseada nos pools exigidos por pool_chromo."""
    if ctx is None:
        ctx = build_eval_context(instance, parameters)

    R_val, M_val, F_val, objetivo = _compute_objective_from_layout(
        ind, pools_na_regiao, cat_regiao, ctx
    )
    pools_exigidos = len(set(ind.pool_chromo))
    if ctx.max_pools is not None and pools_exigidos > ctx.max_pools:
        penalidade_inviabilidade += 10.0 * (pools_exigidos - ctx.max_pools)

    ind.R = float(R_val)
    ind.M = float(M_val)
    ind.F = float(F_val)
    ind.factivel = penalidade_inviabilidade == 0.0
    ind.fitness = float(objetivo) + penalidade_inviabilidade
    return ind.fitness


def _avaliar_fast(
    ind: Individuo,
    ctx: EvalContext,
    *,
    use_best_fit: bool,
    use_deficit_composto: bool,
) -> float:
    """Avaliacao rapida sem alocacao de cronograma completo ou dicionarios densos."""
    num_pools = ctx.num_pools
    num_regions = ctx.num_regions
    pool_chromo = ind.pool_chromo

    seq_por_pool: list[list[int]] = [[] for _ in range(num_pools)]
    for op in ind.ops_order_chromo:
        seq_por_pool[pool_chromo[op]].append(op)

    blocks = [0] * num_pools
    sched_cache = ctx.sched_cache
    for pool in range(num_pools):
        seq = seq_por_pool[pool]
        if not seq:
            continue
        key = tuple(seq)
        bp = sched_cache.get(key)
        if bp is None:
            bp = _schedule_pool_peak(seq, ctx)
            if len(sched_cache) >= _MAX_SCHED_CACHE:
                sched_cache.clear()
            sched_cache[key] = bp
        blocks[pool] = bp

    block_sizes = ctx.block_sizes
    pool_cats = ctx.pool_cats
    reg_caps = ctx.reg_caps
    max_blocks_mat = ctx.max_blocks_mat
    max_reg_cap = ctx.max_reg_cap

    cat_rem: dict[str, int] = {}
    pools_ativos = 0
    if use_best_fit:
        for pool in range(num_pools):
            n_j = blocks[pool]
            if n_j > 0:
                pools_ativos += 1
                cat_p = pool_cats[pool]
                cat_rem[cat_p] = cat_rem.get(cat_p, 0) + block_sizes[pool] * n_j
    else:
        for pool in range(num_pools):
            if blocks[pool] > 0:
                pools_ativos += 1

    capac_restante = list(reg_caps)
    cat_regiao: list[str | None] = [None] * num_regions
    R_val = 0
    M_val = 0
    deficit_mem = 0
    penalidade_first_fit = 0.0

    for pool in ind.pool_order_chromo:
        n_j = blocks[pool]
        if n_j == 0:
            continue

        mem_nec = block_sizes[pool] * n_j
        cat_p = pool_cats[pool]
        if use_best_fit:
            reg_esc = _select_region_best_fit(
                cat_p=cat_p,
                n_j=n_j,
                mem_nec=mem_nec,
                cat_rem_total=cat_rem[cat_p],
                mb_pool=max_blocks_mat[pool],
                cat_regiao=cat_regiao,
                capac_restante=capac_restante,
                num_regions=num_regions,
                max_reg_cap=max_reg_cap,
            )
        else:
            reg_esc = _select_region_first_fit(
                cat_p=cat_p,
                n_j=n_j,
                mem_nec=mem_nec,
                mb_pool=max_blocks_mat[pool],
                cat_regiao=cat_regiao,
                capac_restante=capac_restante,
                num_regions=num_regions,
            )

        if reg_esc is not None:
            if cat_regiao[reg_esc] is None:
                cat_regiao[reg_esc] = cat_p
                R_val += reg_caps[reg_esc]
            capac_restante[reg_esc] -= mem_nec
            M_val += mem_nec
            if use_best_fit:
                cat_rem[cat_p] -= mem_nec
        else:
            if use_deficit_composto:
                deficit_mem += mem_nec
            else:
                penalidade_first_fit += 10.0 + (mem_nec / max_reg_cap)

    if use_deficit_composto:
        deficit_pools = (
            max(0, pools_ativos - ctx.max_pools)
            if ctx.max_pools is not None
            else 0
        )
        if deficit_mem > 0 or deficit_pools > 0:
            penalidade = (
                _PENALIDADE_BASE
                + _PESO_DEFICIT_MEM * (deficit_mem / ctx.M_bar)
                + _PESO_DEFICIT_POOLS * deficit_pools
            )
        else:
            penalidade = 0.0
    else:
        penalidade = penalidade_first_fit
        if ctx.max_pools is not None and pools_ativos > ctx.max_pools:
            penalidade += 10.0 * (pools_ativos - ctx.max_pools)

    frag_table = ctx.frag_table
    F_val = 0
    for op, pool in enumerate(pool_chromo):
        F_val += frag_table[op][pool]

    objetivo = ctx.wR * R_val + ctx.wM * M_val + ctx.wF * F_val

    ind.R = float(R_val)
    ind.M = float(M_val)
    ind.F = float(F_val)
    ind.factivel = penalidade == 0.0
    ind.fitness = float(objetivo) + penalidade
    return ind.fitness


def avaliar_individuo(
    ind: Individuo,
    instance: Instance,
    parameters: dict[str, Any],
    ctx: EvalContext | None = None,
    *,
    decoder_temporal: Callable[..., Any] = decodificar_temporal,
    decoder_espacial: Callable[..., Any] = best_fit,
    fitness: Callable[..., float] = calcular_fitness,
) -> float:
    """Decodifica o individuo e atualiza R, M, F, factibilidade e fitness."""
    if ctx is None:
        ctx = build_eval_context(instance, parameters)

    if (
        decoder_temporal is decodificar_temporal
        and decoder_espacial in (best_fit, first_fit)
        and fitness in (calcular_fitness, calcular_fitness_pools_exigidos)
    ):
        return _avaliar_fast(
            ind,
            ctx,
            use_best_fit=(decoder_espacial is best_fit),
            use_deficit_composto=(fitness is calcular_fitness),
        )

    _, _, blocks = decoder_temporal(ind, instance, parameters)
    pools_na_regiao, cat_regiao, _, penalidade = decoder_espacial(ind, instance, parameters, blocks)
    return fitness(ind, instance, parameters, pools_na_regiao, cat_regiao, penalidade)


def decodificar_solucao(
    ind: Individuo,
    instance: Instance,
    parameters: dict[str, Any],
    ctx: EvalContext | None = None,
    *,
    decoder_temporal: Callable[..., Any] = decodificar_temporal,
    decoder_espacial: Callable[..., Any] = best_fit,
) -> dict[str, Any]:
    """Reconstroi o cronograma completo, mapa espacial e valida R, M, F via model.py."""
    if ctx is None:
        ctx = build_eval_context(instance, parameters)

    if decoder_temporal is decodificar_temporal:
        ocupacao, cronograma, blocks = decodificar_temporal(ind, instance, parameters, ctx)
    else:
        ocupacao, cronograma, blocks = decoder_temporal(ind, instance, parameters)

    if decoder_espacial in (best_fit, first_fit):
        pools_na_regiao, cat_regiao, capac_restante, deficit_mem = decoder_espacial(
            ind, instance, parameters, blocks, ctx
        )
    else:
        pools_na_regiao, cat_regiao, capac_restante, deficit_mem = decoder_espacial(
            ind, instance, parameters, blocks
        )

    blocks_region = {(j, b): 0 for j in instance.pools for b in instance.regions}
    pools_instalados = 0
    for b, pools in enumerate(pools_na_regiao):
        for pool, n_j, _ in pools:
            blocks_region[pool, b] = n_j
            pools_instalados += 1

    variables = {
        "x": {
            (op, j): 1 if ind.pool_chromo[op] == j else 0
            for op in instance.operations
            for j in instance.pools
        },
        "blocks_region": blocks_region,
        "used_region": {
            b: 1 if cat_regiao[b] is not None else 0
            for b in instance.regions
        },
    }
    R_val, M_val, F_val, objetivo = objective_expressions(instance, variables, parameters)
    deficit_pools = (
        max(0, pools_instalados - ctx.max_pools)
        if ctx.max_pools is not None
        else 0
    )
    factivel = deficit_mem == 0 and deficit_pools == 0

    return {
        "ocupacao": ocupacao,
        "cronograma": cronograma,
        "blocks": blocks,
        "capac_restante": capac_restante,
        "cat_regiao": cat_regiao,
        "pools_na_regiao": pools_na_regiao,
        "R": float(R_val),
        "M": float(M_val),
        "F": float(F_val),
        "objective": float(objetivo),
        "factivel": factivel,
        "deficit_mem": float(deficit_mem),
        "deficit_pools": deficit_pools,
    }


def construir_inspecao_solucao(
    ind: Individuo,
    instance: Instance,
    parameters: dict[str, Any],
    *,
    decoder_temporal: Callable[..., Any] = decodificar_temporal,
    decoder_espacial: Callable[..., Any] = best_fit,
) -> dict[str, Any]:
    """Extrai o mapa espacial e o cronograma temporal da solucao em formato serializavel."""
    ocupacao, cronograma, blocks = decoder_temporal(ind, instance, parameters)
    pools_na_regiao, cat_regiao, capac_restante, _ = decoder_espacial(ind, instance, parameters, blocks)

    mapa_espacial: list[dict[str, Any]] = []
    for b in instance.regions:
        cap_total = int(instance.region_capacity[b])
        usado = int(cap_total - capac_restante[b])
        offset = 0
        pools_regiao: list[dict[str, Any]] = []
        for pool, n_j, mem in pools_na_regiao[b]:
            pools_regiao.append(
                {
                    "pool": int(pool),
                    "blocos": int(n_j),
                    "block_size": int(instance.block_size[pool]),
                    "bytes": int(mem),
                    "offset_inicio": int(offset),
                    "offset_fim": int(offset + mem - 1),
                }
            )
            offset += mem
        mapa_espacial.append(
            {
                "regiao": int(b),
                "ativa": cat_regiao[b] is not None,
                "categoria": cat_regiao[b],
                "capacidade_total": cap_total,
                "bytes_usados": usado,
                "bytes_livres": int(capac_restante[b]),
                "pools": pools_regiao,
            }
        )

    cronograma_temporal: list[dict[str, Any]] = []
    for j in instance.pools:
        if blocks[j] == 0:
            continue
        ops_assoc = [int(op) for op in instance.operations if ind.pool_chromo[op] == j]
        execucoes = [
            {
                "operacao": int(op),
                "memoria": int(instance.memory[op]),
                "inicio": int(ini),
                "fim": int(fim - 1),
            }
            for op, ini, fim in sorted(cronograma[j], key=lambda item: (item[1], item[0]))
        ]
        cronograma_temporal.append(
            {
                "pool": int(j),
                "block_size": int(instance.block_size[j]),
                "pico_blocos": int(blocks[j]),
                "operacoes_associadas": ops_assoc,
                "ocupacao_por_periodo": [int(v) for v in ocupacao[j]],
                "execucoes": execucoes,
            }
        )

    return {
        "factivel": bool(ind.factivel),
        "fitness": float(ind.fitness) if ind.fitness is not None else None,
        "R": float(ind.R) if ind.R is not None else None,
        "M": float(ind.M) if ind.M is not None else None,
        "F": float(ind.F) if ind.F is not None else None,
        "mapa_espacial": mapa_espacial,
        "cronograma_temporal": cronograma_temporal,
    }


def inspecionar_solucao(
    ind: Individuo,
    instance: Instance,
    parameters: dict[str, Any],
    *,
    decoder_temporal: Callable[..., Any] = decodificar_temporal,
    decoder_espacial: Callable[..., Any] = best_fit,
) -> None:
    """Imprime o mapa espacial de SRAM e o cronograma temporal por pool."""
    inspecao = construir_inspecao_solucao(
        ind,
        instance,
        parameters,
        decoder_temporal=decoder_temporal,
        decoder_espacial=decoder_espacial,
    )
    horizon = instance.horizon
    fit_str = f"{inspecao['fitness']:.6f}" if inspecao["fitness"] is not None else "None"

    print(f" **** INSPEÇÃO DA SOLUÇÃO (Viabilidade: {inspecao['factivel']} | Obj: {fit_str}) *****")
    print(f"Critérios:  R: {inspecao['R']} | M: {inspecao['M']} | F: {inspecao['F']}\n")

    print(" **** MAPA ESPACIAL (REGIOES DE SRAM) ****")
    for regiao in inspecao["mapa_espacial"]:
        status = f"ATIVA [Categoria: {regiao['categoria']}]" if regiao["ativa"] else "INATIVA"
        print(f"Regiao {regiao['regiao']} ({status}): {regiao['bytes_usados']}/{regiao['capacidade_total']} bytes")
        for pool in regiao["pools"]:
            print(
                f"  -> Pool {pool['pool']}: {pool['blocos']} blocos x {pool['block_size']}B = {pool['bytes']}B "
                f"(offset {pool['offset_inicio']}..{pool['offset_fim']})"
            )

    print("\n **** CRONOGRAMA TEMPORAL POR POOL ****")
    for item in inspecao["cronograma_temporal"]:
        print(
            f"Pool {item['pool']} (bloco={item['block_size']}B, pico={item['pico_blocos']} blocos) "
            f"| Ops associadas: {item['operacoes_associadas']}"
        )
        print(f"  Ocupacao por periodo [0..{horizon - 1}]: {item['ocupacao_por_periodo']}")
        for ex in item["execucoes"]:
            print(f"    Op {ex['operacao']} (s={ex['memoria']}B): t in [{ex['inicio']}, {ex['fim']}]")
