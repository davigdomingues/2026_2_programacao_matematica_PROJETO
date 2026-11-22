"""Backend do Algoritmo Genético para a formulação de memory pools."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
import random
import time
from typing import Any

from .model import Instance, model_parameters, objective_expressions

################################################################################################################################################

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

################################################################################################################################################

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

################################################################################################################################################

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

################################################################################################################################################

# função para decodificar os cromossomos de um indivíduo, calculando R, M, F e preenchendo o fitness
def avaliar_individuo(ind: Individuo, instance: Instance, parameters: dict[str, Any]) -> float:
    num_regions = len(instance.regions)
    horizon = instance.horizon

    # etapa 1: escalonamento temporal demanda a demanda (intercalado)
    ocupacao = [[0] * horizon for _ in instance.pools]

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

    blocks = [max(ocupacao[j]) for j in instance.pools]

    # etapa 2: alocação espacial nas Regiões de SRAM
    capac_restante = list(instance.region_capacity)
    cat_regiao: list[str | None] = [None] * num_regions
    blocks_region = {(j, b): 0 for j in instance.pools for b in instance.regions}

    pools_instalados = 0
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
            blocks_region[pool, regiao_escolhida] = n_j
            cat_regiao[regiao_escolhida] = cat_pool
            capac_restante[regiao_escolhida] -= mem_necessaria
            pools_instalados += 1
        else:
            penalidade_inviabilidade += 10.0 + (mem_necessaria / max(instance.region_capacity))

    # verificação da possível restrição de número máximo de pools
    if instance.max_pools is not None and pools_instalados > instance.max_pools:
        penalidade_inviabilidade += 10.0 * (pools_instalados - instance.max_pools)

    # avaliação por objective_expressions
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

################################################################################################################################################

# função para visualizar uma solução, similar a função de avaliação
def inspecionar_solucao(ind: Individuo, instance: Instance, parameters: dict[str, Any]) -> None:
    num_regions = len(instance.regions)
    horizon = instance.horizon

    # reconstrução do escalonamento temporal demanda a demanda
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

    # reconstrução da alocação espacial nas regioes
    capac_restante = list(instance.region_capacity)
    cat_regiao: list[str | None] = [None] * num_regions
    pools_na_regiao: list[list[tuple[int, int, int]]] = [[] for _ in instance.regions]

    for pool in ind.pool_order_chromo:
        n_j = blocks[pool]
        if n_j == 0:
            continue

        mem_necessaria = instance.block_size[pool] * n_j
        cat_pool = instance.category[pool]

        regiao_escolhida = None
        for b in instance.regions:
            if (
                cat_regiao[b] == cat_pool
                and n_j <= parameters["max_blocks"][pool, b]
                and capac_restante[b] >= mem_necessaria
            ):
                regiao_escolhida = b
                break

        if regiao_escolhida is None:
            for b in instance.regions:
                if (
                    cat_regiao[b] is None
                    and n_j <= parameters["max_blocks"][pool, b]
                    and capac_restante[b] >= mem_necessaria
                ):
                    regiao_escolhida = b
                    break

        if regiao_escolhida is not None:
            cat_regiao[regiao_escolhida] = cat_pool
            capac_restante[regiao_escolhida] -= mem_necessaria
            pools_na_regiao[regiao_escolhida].append((pool, n_j, mem_necessaria))

    # exibição
    print(f" **** INSPEÇÃO DA SOLUÇÃO (Viabilidade: {ind.factivel} | Obj: {ind.fitness:.6f}) *****")
    print(f"Critérios:  R: {ind.R} | M: {ind.M} | F: {ind.F}\n")

    print(" **** MAPA ESPACIAL (REGIOES DE SRAM) ****")
    for b in instance.regions:
        cap_total = instance.region_capacity[b]
        usado = cap_total - capac_restante[b]
        status = f"ATIVA [Categoria: {cat_regiao[b]}]" if cat_regiao[b] else "INATIVA"
        print(f"Regiao {b} ({status}): {usado}/{cap_total} bytes")
        offset = 0
        for pool, n_j, mem in pools_na_regiao[b]:
            print(
                f"  -> Pool {pool}: {n_j} blocos x {instance.block_size[pool]}B = {mem}B "
                f"(offset {offset}..{offset + mem - 1})"
            )
            offset += mem

    print("\n **** CRONOGRAMA TEMPORAL POR POOL ****")
    for j in instance.pools:
        if blocks[j] == 0:
            continue
        ops_assoc = [op for op in instance.operations if ind.pool_chromo[op] == j]
        print(f"Pool {j} (bloco={instance.block_size[j]}B, pico={blocks[j]} blocos) | Ops associadas: {ops_assoc}")
        print(f"  Ocupacao por periodo [0..{horizon-1}]: {ocupacao[j]}")
        for op, ini, fim in sorted(cronograma[j], key=lambda item: (item[1], item[0])):
            print(f"    Op {op} (s={instance.memory[op]}B): t in [{ini}, {fim - 1}]")

################################################################################################################################################
# operadores genéticos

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
def mutar_individuo(ind: Individuo, pools_validos: list[list[int]], rng: random.Random) -> None:
    # etapa 1: mutação no pool_chromo (troca pool de uma operação por outro compatível)
    if ind.pool_chromo and rng.random() < 0.5:
        op_idx = rng.randrange(len(ind.pool_chromo))
        opcoes = pools_validos[op_idx]
        if len(opcoes) > 1:
            atual = ind.pool_chromo[op_idx]
            candidatos = [p for p in opcoes if p != atual]
            ind.pool_chromo[op_idx] = rng.choice(candidatos)

    # etapa 2: mutação em ops_order_chromo (troca ou inversão na fila intercalada de inserção de operações)
    n_demandas = len(ind.ops_order_chromo)
    if n_demandas >= 2 and rng.random() < 0.6:
        i, j = sorted(rng.sample(range(n_demandas), 2))
        if rng.random() < 0.5:
            ind.ops_order_chromo[i], ind.ops_order_chromo[j] = ind.ops_order_chromo[j], ind.ops_order_chromo[i]
        else:
            ind.ops_order_chromo[i : j + 1] = reversed(ind.ops_order_chromo[i : j + 1])

    # etapa 3: mutação em pool_order_chromo (troca ou inversão na ordem de inserção de pools)
    n_pools = len(ind.pool_order_chromo)
    if n_pools >= 2 and rng.random() < 0.5:
        i, j = sorted(rng.sample(range(n_pools), 2))
        if rng.random() < 0.5:
            ind.pool_order_chromo[i], ind.pool_order_chromo[j] = ind.pool_order_chromo[j], ind.pool_order_chromo[i]
        else:
            ind.pool_order_chromo[i : j + 1] = reversed(ind.pool_order_chromo[i : j + 1])

    # invalida fitness anterior após mutação
    ind.fitness = None

# seleção do melhor indivíduo entre k sorteados
def selecao_torneio(populacao: list[Individuo], rng: random.Random, k: int = 3) -> Individuo:
    candidatos = rng.sample(populacao, min(k, len(populacao)))
    return min(candidatos, key=lambda ind: ind.fitness if ind.fitness is not None else float("inf"))

################################################################################################################################################

def run_genetic(
    instance: Instance,
    time_limit: float = 180.0,
    pop_size: int = 100,
    n_geracoes: int = 10000,
    taxa_crossover: float = 0.7,
    taxa_mutacao: float = 0.5,
    taxa_elitismo: float = 0,
    taxa_inversao_piores: float = 0.5,
    tol_melhora: float = 1e-6,
    max_sem_melhora: int = 1000,
    seed: int = 42,
) -> dict[str, Any]:

    inicio_tempo = time.perf_counter()
    parameters = model_parameters(instance)
    rng = random.Random(seed)

    pools_validos = [
        [pool for pool in instance.pools if parameters["compatible"][op, pool] == 1]
        for op in instance.operations
    ]

    # criação e validação da população inicial
    populacao = criar_populacao(instance, pop_size, rng, parameters["compatible"])
    validar_populacao(populacao, instance, parameters["compatible"])
    print(f"População inicial criada com {len(populacao)} indivíduos.")

    # avaliação inicial
    for ind in populacao:
        if ind.fitness is None:
            avaliar_individuo(ind, instance, parameters)

    populacao.sort(key=lambda ind: ind.fitness)  
    best = populacao[0].clonar()
    melhor_fitness_ref = best.fitness

    total_crossovers = 0
    total_mutacoes = 0
    geracoes_sem_melhora = 0
    geracoes_executadas = 0
    historico_melhor: list[float] = [best.fitness]  

    n_elite = max(1, int(pop_size * taxa_elitismo))
    n_piores_mantidos = max(0, int(pop_size * taxa_inversao_piores))
    n_prole_alvo = pop_size - n_elite - n_piores_mantidos

    # laço principal de evolução
    for gen in range(1, n_geracoes + 1):
        if time_limit is not None and (time.perf_counter() - inicio_tempo) >= time_limit:
            print(f"Limite de tempo ({time_limit}s) atingido na geração {gen - 1}.")
            break

        geracoes_executadas = gen
        nova_prole: list[Individuo] = []

        # etapa 1: reprodução (seleção, cross-over, mutação)
        while len(nova_prole) < n_prole_alvo:
            pai1 = selecao_torneio(populacao, rng, k=3)
            pai2 = selecao_torneio(populacao, rng, k=3)

            if rng.random() < taxa_crossover:
                filho1, filho2 = cruzar_individuos(pai1, pai2, rng)
                total_crossovers += 1
            else:
                filho1 = pai1.clonar()
                filho2 = pai2.clonar()

            for filho in (filho1, filho2):
                if rng.random() < taxa_mutacao:
                    mutar_individuo(filho, pools_validos, rng)
                    total_mutacoes += 1
                if filho.fitness is None:
                    avaliar_individuo(filho, instance, parameters)
                nova_prole.append(filho)
                if len(nova_prole) >= n_prole_alvo:
                    break

        # etapa 2: substituição e inversão (elitismo, nova prole, piores para diversidade)
        elite = [ind.clonar() for ind in populacao[:n_elite]]
        piores_diversidade = (
            [ind.clonar() for ind in populacao[-n_piores_mantidos:]]
            if n_piores_mantidos > 0
            else []
        )

        populacao = elite + nova_prole + piores_diversidade

        # etapa 3: seleção / Ordenação da nova geração e atualização do melhor global
        populacao.sort(key=lambda ind: ind.fitness)  
        melhor_da_geracao = populacao[0]

        if melhor_da_geracao.fitness < best.fitness:  
            if (melhor_fitness_ref - melhor_da_geracao.fitness) > tol_melhora:  
                melhor_fitness_ref = melhor_da_geracao.fitness
                geracoes_sem_melhora = 0
            else:
                geracoes_sem_melhora += 1
            best = melhor_da_geracao.clonar()
        else:
            geracoes_sem_melhora += 1

        historico_melhor.append(best.fitness)  

        # critério de parada por estagnação
        if geracoes_sem_melhora >= max_sem_melhora:
            print(f"Parada antecipada na geração {gen}: {max_sem_melhora} gerações sem melhora > {tol_melhora}.")
            break

    tempo_total = time.perf_counter() - inicio_tempo

    # inspeção da melhor solução encontrada
    inspecionar_solucao(best, instance, parameters)

    # composição dos resultados
    result: dict[str, Any] = {
        "best_individuo": best,
        "fitness": best.fitness,
        "factivel": best.factivel,
        "R": best.R,
        "M": best.M,
        "F": best.F,
        "pool_chromo": best.pool_chromo,
        "ops_order_chromo": best.ops_order_chromo,
        "pool_order_chromo": best.pool_order_chromo,
        "geracoes_executadas": geracoes_executadas,
        "total_crossovers": total_crossovers,
        "total_mutacoes": total_mutacoes,
        "tempo_execucao": tempo_total,
        "historico_fitness": historico_melhor,
    }

    print(result["historico_fitness"])

    return result
