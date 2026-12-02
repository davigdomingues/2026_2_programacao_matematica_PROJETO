"""Funcionalidades do Algoritmo Genético para memory pools."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
import random
from typing import Any

from .model import Instance, objective_expressions

# Indivíduos e população

@dataclass
class Individuo:
    pool_chromo: list[int]
    ops_order_chromo: list[int]  # permutação com repetição (cada op aparece demand[op] vezes)
    pool_order_chromo: list[int]
    fitness: float | None = None
    R: float | None = None
    M: float | None = None
    F: float | None = None
    factivel: bool = False

    def clonar(self) -> Individuo:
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

# Inicialização

def criar_populacao(instance: Instance, pop_size: int, rng: random.Random, compatible: dict[tuple[int, int], int]) -> list[Individuo]:
    J = len(instance.pools)

    pools_validos = [
        [pool for pool in instance.pools if compatible[op, pool] == 1]
        for op in instance.operations
    ]

    # lista base contendo cada operação 'op' repetida 'demand[op]' vezes
    demandas_base: list[int] = []
    for op in instance.operations:
        demandas_base.extend([op] * instance.demand[op])

    total_demandas = len(demandas_base)

    populacao: list[Individuo] = []
    for _ in range(pop_size):
        # atribuição de pool compatível para cada operação k
        pool_chromo = [rng.choice(pools_validos[op]) for op in instance.operations]

        # permutação global intercalando operações (independente de categoria) e suas demandas
        ops_order_chromo = rng.sample(demandas_base, total_demandas)

        # permutação da ordem de alocação dos pools nas regiões de SRAM
        pool_order_chromo = rng.sample(list(instance.pools), J)

        populacao.append(
            Individuo(
                pool_chromo=pool_chromo,
                ops_order_chromo=ops_order_chromo,
                pool_order_chromo=pool_order_chromo,
            )
        )

    return populacao

# Validação

def validar_populacao(populacao: list[Individuo], instance: Instance, compatible: dict[tuple[int, int], int]) -> None:
    num_ops = len(instance.operations)
    num_pools = len(instance.pools)

    # contagem esperada de aparições de cada operação no cromossomo de demandas
    contagem_esperada = Counter({op: instance.demand[op] for op in instance.operations if instance.demand[op] > 0})
    total_demandas_esperado = sum(contagem_esperada.values())

    assert len(populacao) > 0, "População vazia"

    # validação de cada indivíduo
    for idx, ind in enumerate(populacao):
        # tamanhos dos cromossomos
        assert len(ind.pool_chromo) == num_ops, f"Ind {idx}: pool_chromo com tamanho inválido"
        assert len(ind.ops_order_chromo) == total_demandas_esperado, (
            f"Ind {idx}: ops_order_chromo com tamanho inválido ({len(ind.ops_order_chromo)} != {total_demandas_esperado})"
        )
        assert len(ind.pool_order_chromo) == num_pools, f"Ind {idx}: pool_order_chromo com tamanho inválido"

        # verificação da compatilidade com o pool escolhido em pool_chromo
        for op, pool in enumerate(ind.pool_chromo):
            assert compatible[op, pool] == 1, (
                f"Ind {idx}: operação {op} recebeu um pool incompatível {pool}"
            )

        # valida se cada operação aparece exatamente demand[op] vezes
        assert Counter(ind.ops_order_chromo) == contagem_esperada, (
            f"Ind {idx}: contagem de demandas inválida em ops_order_chromo"
        )

        # validação do pool_order_chromo
        assert set(ind.pool_order_chromo) == set(instance.pools), (
            f"Ind {idx}: pool_order_chromo não é uma permutação válida dos pools"
        )

# Decodificação, avaliação e inspeção

def decodificar_temporal(
    ind: Individuo, instance: Instance, parameters: dict[str, Any]
) -> tuple[list[list[int]], dict[int, list[tuple[int, int, int]]], list[int]]:
    """Retorna ocupação por período, cronograma por pool e picos de blocos."""
    horizon = instance.horizon
    ocupacao = [[0] * horizon for _ in instance.pools]
    cronograma: dict[int, list[tuple[int, int, int]]] = {j: [] for j in instance.pools}

    for op in ind.ops_order_chromo:
        pool = ind.pool_chromo[op]
        duracao = instance.duration[op]
        starts_validos = parameters["starts"][op]

        melhor_t = min(
            starts_validos,
            key=lambda t: max(ocupacao[pool][t : t + duracao]),
        )
        for periodo in range(melhor_t, melhor_t + duracao):
            ocupacao[pool][periodo] += 1
        cronograma[pool].append((op, melhor_t, melhor_t + duracao))

    blocks = [max(ocupacao[j]) for j in instance.pools]
    return ocupacao, cronograma, blocks


def first_fit(
    ind: Individuo, instance: Instance, parameters: dict[str, Any], blocks: list[int]
) -> tuple[list[list[tuple[int, int, int]]], list[str | None], list[int], float]:
    """Retorna instalações, categorias, capacidades restantes e penalidade espacial.

    Cada instalação contém o índice do pool, o número de blocos e os bytes ocupados.
    """
    capac_restante = list(instance.region_capacity)
    cat_regiao: list[str | None] = [None] * len(instance.regions)
    pools_na_regiao: list[list[tuple[int, int, int]]] = [[] for _ in instance.regions]

    penalidade_inviabilidade = 0.0

    for pool in ind.pool_order_chromo:
        n_j = blocks[pool]
        if n_j == 0:
            continue

        mem_necessaria = instance.block_size[pool] * n_j
        cat_pool = instance.category[pool]

        regiao_escolhida = None

        # primeiramente, tenta-se aproveitar uma região já atribuída a mesma categoria
        for b in instance.regions:
            if (cat_regiao[b] == cat_pool and n_j <= parameters["max_blocks"][pool, b] and capac_restante[b] >= mem_necessaria):
                regiao_escolhida = b
                break

        # se não for possível (não couber) atribui uma região vazia
        if regiao_escolhida is None:
            for b in instance.regions:
                if (cat_regiao[b] is None and n_j <= parameters["max_blocks"][pool, b] and capac_restante[b] >= mem_necessaria):
                    regiao_escolhida = b
                    break

        if regiao_escolhida is not None:
            pools_na_regiao[regiao_escolhida].append((pool, n_j, mem_necessaria))
            cat_regiao[regiao_escolhida] = cat_pool
            capac_restante[regiao_escolhida] -= mem_necessaria
        else:
            penalidade_inviabilidade += 10.0 + (mem_necessaria / max(instance.region_capacity))

    return pools_na_regiao, cat_regiao, capac_restante, penalidade_inviabilidade


def calcular_fitness(
    ind: Individuo,
    instance: Instance,
    parameters: dict[str, Any],
    pools_na_regiao: list[list[tuple[int, int, int]]],
    cat_regiao: list[str | None],
    penalidade_inviabilidade: float,
) -> float:
    """Calcula R, M, F e atualiza o fitness e a factibilidade do indivíduo."""
    # Verifica o limite de pools exigidos, inclusive os que não foram instalados.
    pools_exigidos = len(set(ind.pool_chromo))
    if instance.max_pools is not None and pools_exigidos > instance.max_pools:
        penalidade_inviabilidade += 10.0 * (pools_exigidos - instance.max_pools)

    blocks_region = {(j, b): 0 for j in instance.pools for b in instance.regions}
    for b, pools in enumerate(pools_na_regiao):
        for pool, n_j, _ in pools:
            blocks_region[pool, b] = n_j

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

    ind.R = float(R_val)
    ind.M = float(M_val)
    ind.F = float(F_val)
    ind.factivel = (penalidade_inviabilidade == 0.0)
    ind.fitness = float(objetivo) + penalidade_inviabilidade

    return ind.fitness


def avaliar_individuo(
    ind: Individuo,
    instance: Instance,
    parameters: dict[str, Any],
    *,
    decoder_temporal: Callable,
    decoder_espacial: Callable,
    fitness: Callable[..., float],
) -> float:
    _, _, blocks = decoder_temporal(ind, instance, parameters)
    pools_na_regiao, cat_regiao, _, penalidade = decoder_espacial(ind, instance, parameters, blocks)
    return fitness(ind, instance, parameters, pools_na_regiao, cat_regiao, penalidade)


# Inspeção

def construir_inspecao_solucao(
    ind: Individuo,
    instance: Instance,
    parameters: dict[str, Any],
    *,
    decoder_temporal: Callable,
    decoder_espacial: Callable,
) -> dict[str, Any]:
    """Extrai o mapa espacial e o cronograma temporal da solução em formato serializável."""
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
    decoder_temporal: Callable,
    decoder_espacial: Callable,
) -> None:
    inspecao = construir_inspecao_solucao(
        ind,
        instance,
        parameters,
        decoder_temporal=decoder_temporal,
        decoder_espacial=decoder_espacial,
    )
    horizon = instance.horizon

    print(f" **** INSPEÇÃO DA SOLUÇÃO (Viabilidade: {inspecao['factivel']} | Obj: {inspecao['fitness']:.6f}) *****")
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
        print(f"  Ocupacao por periodo [0..{horizon-1}]: {item['ocupacao_por_periodo']}")
        for ex in item["execucoes"]:
            print(f"    Op {ex['operacao']} (s={ex['memoria']}B): t in [{ex['inicio']}, {ex['fim']}]")

# Operadores genéticos

# order Crossover para permutações sem repetição (pools)
def order_crossover_unico(p1: list[int], p2: list[int], rng: random.Random) -> list[int]:
    n = len(p1)
    if n <= 2:
        return list(p1) # retorna uma cópia do primeiro pai
    a, b = sorted(rng.sample(range(n), 2)) # sorteio de dois pontos de corte distintos (com a < b) para delimitar o segmento herdado de p1
    filho: list[int | None] = [None] * n
    filho[a : b + 1] = p1[a : b + 1]
    usados = set(filho[a : b + 1])

    idx = (b + 1) % n

    # iteração sobre os genes de p2 de forma circular a partir de b+1, preservando a ordem relativa em que aparecem
    for gene in p2[b + 1 :] + p2[: b + 1]:
        if gene not in usados:
            filho[idx] = gene
            usados.add(gene)
            idx = (idx + 1) % n
    return filho  

# order Crossover adaptado para permutações com repetição (operações)
def order_crossover_multiset(p1: list[int], p2: list[int], rng: random.Random) -> list[int]:
    n = len(p1)
    if n <= 2:
        return list(p1) # retorna uma cópia do primeiro pai

    a, b = sorted(rng.sample(range(n), 2)) # sorteio de dois pontos de corte distintos (com a < b) para delimitar o segmento herdado de p1
    filho: list[int | None] = [None] * n
    fatia = p1[a : b + 1]
    filho[a : b + 1] = fatia

    faltantes = Counter(p1) - Counter(fatia) # cálculo de quantas cópias de cada operação ainda precisam ser preenchidas (contagem de frequência).

    idx = (b + 1) % n

    # iteração sobre p2 circularmente a partir de b+1 para herdar sua ordem relativa
    for gene in p2[b + 1 :] + p2[: b + 1]:
        # caso ainda reste cota da operação, insere-se no filho e decrementa-se o saldo
        if faltantes[gene] > 0:
            filho[idx] = gene
            faltantes[gene] -= 1
            idx = (idx + 1) % n

    return filho  

# geração de dois filhos combinando os três cromossomos dos pais
def cruzar_individuos(pai1: Individuo, pai2: Individuo, rng: random.Random) -> tuple[Individuo, Individuo]:
    # etap 1: crossover uniforme no pool_chromo
    f1_pool = []
    f2_pool = []
    for g1, g2 in zip(pai1.pool_chromo, pai2.pool_chromo):
        if rng.random() < 0.5:
            f1_pool.append(g1)
            f2_pool.append(g2)
        else:
            f1_pool.append(g2)
            f2_pool.append(g1)

    # etapa 2: order crossover com multiset na sequência intercalada de demandas de operações
    f1_ops = order_crossover_multiset(pai1.ops_order_chromo, pai2.ops_order_chromo, rng)
    f2_ops = order_crossover_multiset(pai2.ops_order_chromo, pai1.ops_order_chromo, rng)

    # etapa 3: order crossover na ordem de inserção dos pools
    f1_order = order_crossover_unico(pai1.pool_order_chromo, pai2.pool_order_chromo, rng)
    f2_order = order_crossover_unico(pai2.pool_order_chromo, pai1.pool_order_chromo, rng)

    return (
        Individuo(pool_chromo=f1_pool, ops_order_chromo=f1_ops, pool_order_chromo=f1_order),
        Individuo(pool_chromo=f2_pool, ops_order_chromo=f2_ops, pool_order_chromo=f2_order),
    )

# mutação in-place nos cromossomos do indivíduo
def mutar_individuo(
    ind: Individuo,
    pools_validos: list[list[int]],
    rng: random.Random,
    *,
    prob_classes: float,
    prob_temporal: float,
    prob_espacial: float,
) -> None:
    # etapa 1: mutação no pool_chromo (troca pool de uma operação por outro compatível)
    if ind.pool_chromo and rng.random() < prob_classes:
        op_idx = rng.randrange(len(ind.pool_chromo))
        opcoes = pools_validos[op_idx]
        if len(opcoes) > 1:
            atual = ind.pool_chromo[op_idx]
            candidatos = [p for p in opcoes if p != atual]
            ind.pool_chromo[op_idx] = rng.choice(candidatos)

    # etapa 2: mutação em ops_order_chromo (troca ou inversão na fila intercalada de inserção de operações)
    n_demandas = len(ind.ops_order_chromo)
    if n_demandas >= 2 and rng.random() < prob_temporal:
        i, j = sorted(rng.sample(range(n_demandas), 2))
        if rng.random() < 0.5:
            ind.ops_order_chromo[i], ind.ops_order_chromo[j] = ind.ops_order_chromo[j], ind.ops_order_chromo[i]
        else:
            ind.ops_order_chromo[i : j + 1] = reversed(ind.ops_order_chromo[i : j + 1])

    # etapa 3: mutação em pool_order_chromo (troca ou inversão na ordem de inserção de pools)
    n_pools = len(ind.pool_order_chromo)
    if n_pools >= 2 and rng.random() < prob_espacial:
        i, j = sorted(rng.sample(range(n_pools), 2))
        if rng.random() < 0.5:
            ind.pool_order_chromo[i], ind.pool_order_chromo[j] = ind.pool_order_chromo[j], ind.pool_order_chromo[i]
        else:
            ind.pool_order_chromo[i : j + 1] = reversed(ind.pool_order_chromo[i : j + 1])

    # invalida fitness anterior após mutação
    ind.fitness = None

# seleção do melhor indivíduo entre k sorteados
def selecao_torneio(populacao: list[Individuo], rng: random.Random, k: int) -> Individuo:
    candidatos = rng.sample(populacao, min(k, len(populacao)))
    return min(candidatos, key=lambda ind: ind.fitness if ind.fitness is not None else float("inf"))


# Substituição populacional

def substituir_populacao(
    populacao: list[Individuo],
    nova_prole: list[Individuo],
    n_elite: int,
    n_piores_mantidos: int,
) -> list[Individuo]:
    """Combina elites e piores da população ordenada com a nova prole."""
    elite = [ind.clonar() for ind in populacao[:n_elite]]
    piores_diversidade = (
        [ind.clonar() for ind in populacao[-n_piores_mantidos:]]
        if n_piores_mantidos > 0
        else []
    )

    return elite + nova_prole + piores_diversidade
