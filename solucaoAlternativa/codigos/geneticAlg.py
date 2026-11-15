"""Backend do Algoritmo Genético para a formulacao de memory pools."""

from __future__ import annotations

import importlib
from dataclasses import dataclass
import random
from typing import Any

from .model import Instance, model_parameters, objective_expressions

################################################################################################################################################

@dataclass
class Individuo:
    pool_chromo: list[int]
    ops_por_cat_chromo: dict[str, list[int]]
    pool_order_chromo: list[int]
    fitness: float | None = None
    R: float | None = None
    M: float | None = None
    F: float | None = None
    factivel: bool = False

################################################################################################################################################

def criar_populacao(instance: Instance, pop_size: int, rng: random.Random, compatible: dict[tuple[int, int], int]) -> list[Individuo]:
    k = len(instance.operations)
    J = len(instance.pools)
    
    categorias = tuple(dict.fromkeys(instance.category))

    pools_validos = [[pool for pool in instance.pools if compatible[op, pool] == 1] for op in instance.operations]

    ops_base = {cat: [] for cat in categorias}
    for op in instance.operations:
        cat = instance.operation_category[op]
        if cat in ops_base:
            ops_base[cat].append(op)

    populacao: list[Individuo] = []
    for _ in range(pop_size):
        # atribuição de pool compatível para cada operação k
        pool_chromo = [rng.choice(pools_validos[op]) for op in instance.operations]

        # permutação das operações dentro de cada categoria
        ops_por_cat_chromo = {
            cat: rng.sample(ops, len(ops))
            for cat, ops in ops_base.items()
        }

        # permutação da ordem de alocação dos pools nas regiões de SRAM
        pool_order_chromo = rng.sample(list(instance.pools), J)

        populacao.append(
            Individuo(
                pool_chromo=pool_chromo,
                ops_por_cat_chromo=ops_por_cat_chromo,
                pool_order_chromo=pool_order_chromo,
            )
        )

    return populacao

################################################################################################################################################

def validar_populacao(populacao: list[Individuo], instance: Instance, compatible: dict[tuple[int, int], int],) -> None:
    num_ops = len(instance.operations)
    num_pools = len(instance.pools)
    categorias = set(instance.category)

    # para validação do conjunto esperado de operações por categoria
    ops_esperadas = {
        cat: {op for op in instance.operations if instance.operation_category[op] == cat}
        for cat in categorias
    }

    assert len(populacao) > 0, "População vazia"

    # validação de cada indivíduo
    for idx, ind in enumerate(populacao):
        # tamanhos dos cromossomos
        assert len(ind.pool_chromo) == num_ops, f"Ind {idx}: pool_chromo com tamanho inválido"
        assert len(ind.pool_order_chromo) == num_pools, f"Ind {idx}: pool_order_chromo com tamanho inválido"

        # verificação da compatilidade com o pool escolhido em pool_chromo
        for op, pool in enumerate(ind.pool_chromo):
            assert compatible[op, pool] == 1, (
                f"Ind {idx}: operação {op} recebeu um pool incompatível {pool}"
            )

        # verifica de faltas ou duplicatas na permutação de ops_por_cat_chromo
        assert set(ind.ops_por_cat_chromo.keys()) == categorias, f"Ind {idx}: categorias divergentes"

        # validação do conjunto esperado de operações por categoria
        for cat, ops_list in ind.ops_por_cat_chromo.items():
            assert len(ops_list) == len(ops_esperadas[cat]), f"Ind {idx}: tamanho errado na categoria {cat}."
            assert set(ops_list) == ops_esperadas[cat], f"Ind {idx}: operações inválidas/duplicadas na categoria {cat}."

        # validação do pool_order_chromo
        assert set(ind.pool_order_chromo) == set(instance.pools), (
            f"Ind {idx}: pool_order_chromo não é uma permutação válida dos pools"
        )

################################################################################################################################################

# função para decodificar os cromossomos de um indivíduo, calculando R, M, F e preenchendo o fitness
def avaliar_individuo(ind: Individuo, instance: Instance, parameters: dict[str, Any]) -> float:
    num_regions = len(instance.regions)
    horizon = instance.horizon

    # etapa 1: escalonamento temporal (calcular pico n[j] de cada pool)
    ocupacao = [[0] * horizon for _ in instance.pools]

    for cat_ops in ind.ops_por_cat_chromo.values():
        for op in cat_ops:
            pool = ind.pool_chromo[op]
            duracao = instance.duration[op]
            demanda = instance.demand[op]
            starts_validos = parameters["starts"][op]

            for _ in range(demanda):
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
            penalidade_inviabilidade += 10.0 + (mem_necessaria / max(instance.region_capacity)) # variável, mesmo entre os inviáveis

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
    ind.feasible = penalidade_inviabilidade == 0.0 # 1, se a penalidade for 0
    ind.fitness = float(objetivo) + penalidade_inviabilidade

    return ind.fitness

################################################################################################################################################

# função para visualizar uma solução, similar a função de avaliação
def inspecionar_solucao(ind: Individuo, instance: Instance, parameters: dict[str, Any]) -> None:
    num_regions = len(instance.regions)
    horizon = instance.horizon

    # reconstrução do escalonamento temporal
    ocupacao = [[0] * horizon for _ in instance.pools]
    cronograma: dict[int, list[tuple[int, int, int]]] = {j: [] for j in instance.pools}

    for cat_ops in ind.ops_por_cat_chromo.values():
        for op in cat_ops:
            pool = ind.pool_chromo[op]
            duracao = instance.duration[op]
            demanda = instance.demand[op]
            starts_validos = parameters["starts"][op]

            for _ in range(demanda):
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
    print(f" **** INSPEÇÃO DA SOLUÇÃO (Viabilidade: {ind.feasible} | Obj: {ind.fitness:.6f}) *****")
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
            
def run_genetic(instance: Instance, time_limit: float | None = None) -> dict[str, Any]:
	pop_size = 10 # tamanho da população
	parameters = model_parameters(instance)
	rng = random.Random(42)

	result = {}

	# criação da população inicial
	populacao = criar_populacao(instance, pop_size, rng ,parameters['compatible'])
	validar_populacao(populacao, instance, parameters['compatible'])
	print(f"População com {len(populacao)} indivíduos")

	# visualização de uma amostra da população
	for i, ind in enumerate(populacao[:10]):
		print(f"\n **** Indivíduo {i} ****")
		print(f"  pool_chromo:       {ind.pool_chromo}")
		print(f"  ops_por_cat_chromo: {ind.ops_por_cat_chromo}")
		print(f"  pool_order_chromo: {ind.pool_order_chromo}")

	# laço que avalia cada indivíduo da população inicial
	for ind in populacao:
		if ind.fitness is None:
			obj = avaliar_individuo(ind, instance, parameters)
			print(ind.feasible)
			print(obj)

	# inspeção de uma solução (alocação dos pools e operações)
	inspecionar_solucao(populacao[9], instance, parameters)


	## Definir taxas de cross_over, mutação
	## Definir tolerância de melhora da função objetivo
	## Deninir número máximo de gerações permitido sem melhora da função objetivo
	## (Melhor serem parâmetros de run_genetic)

	## Laço de gerações com:
		## Cross-over (Produz prole "misturando" ordens de inserção de pools)
		## Mutação (Troca a ordem de inserção de pools em um mesmo cromossomo)
		## Substituição (Tira indivíduos da população para o recebimento da nova prole)
		## Inversão (Tira indivíduos da população para permanência dos piores valores de fitness, para variabilidade)
		## Seleção 
		## (Sempre guardando a melhor solução até o momento)
		## (Sempre contando o número de cross-overs)
		## (Sempre contando o número de mutações)

	## Composição de {result}

	return result
