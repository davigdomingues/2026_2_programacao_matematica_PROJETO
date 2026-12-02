"""Coordenação do ciclo evolucionário do Algoritmo Genético."""

from __future__ import annotations

import random
import time
from functools import partial
from typing import Any

from .configuracao import resolver_configuracao
from .funcoes_ag import (
    Individuo,
    avaliar_individuo,
    construir_inspecao_solucao,
    inspecionar_solucao,
    validar_populacao,
)
from .model import Instance, model_parameters


def run_genetic(
    instance: Instance,
    configuracao: dict[str, Any],
    *,
    time_limit: float | None = 180.0,
    n_geracoes: int = 10000,
    tol_melhora: float = 1e-6,
    max_sem_melhora: int | None = 1000,
    seed: int = 42,
    max_evaluations: int | None = None,
    verbose: bool = True,
) -> dict[str, Any]:
    """Executa o AG e acompanha as melhores soluções dentro dos limites solicitados."""

    inicio_tempo = time.perf_counter()
    funcoes, n_elite, n_piores_mantidos = resolver_configuracao(configuracao)
    pop_size = configuracao["pop_size"]
    if max_evaluations is not None and (
        type(max_evaluations) is not int or max_evaluations < pop_size
    ):
        raise ValueError(f"max_evaluations deve ser um inteiro de pelo menos {pop_size}.")
    n_prole_alvo = pop_size - n_elite - n_piores_mantidos
    taxa_crossover = configuracao["cruzamento"]["taxa"]
    mutacao = configuracao["mutacao"]
    taxa_mutacao = mutacao["taxa"]

    decoders = {
        "decoder_temporal": funcoes["decoder_temporal"],
        "decoder_espacial": funcoes["decoder_espacial"],
    }
    avaliar = partial(avaliar_individuo, **decoders, fitness=funcoes["fitness"])
    inspecionar = partial(inspecionar_solucao, **decoders)
    selecionar = partial(funcoes["selecao"], k=configuracao["selecao"]["k"])
    cruzar = funcoes["cruzamento"]
    mutar = partial(
        funcoes["mutacao"],
        prob_classes=mutacao["classes"],
        prob_temporal=mutacao["temporal"],
        prob_espacial=mutacao["espacial"],
    )
    substituir = funcoes["substituicao"]

    parameters = model_parameters(instance)
    rng = random.Random(seed)

    pools_validos = [
        [pool for pool in instance.pools if parameters["compatible"][op, pool] == 1]
        for op in instance.operations
    ]

    avaliacoes_efetivas = 0
    best: Individuo | None = None
    melhor_factivel: Individuo | None = None
    tempo_convergencia: float | None = None

    def avaliar_e_registrar(ind: Individuo) -> None:
        nonlocal avaliacoes_efetivas, best, melhor_factivel, tempo_convergencia

        fitness = avaliar(ind, instance, parameters)
        avaliacoes_efetivas += 1
        if ind.factivel and (melhor_factivel is None or fitness < melhor_factivel.fitness):
            tempo_convergencia = time.perf_counter() - inicio_tempo
            melhor_factivel = ind.clonar()
        if best is None or fitness < best.fitness:
            best = ind.clonar()

    # criação e validação da população inicial
    populacao = funcoes["inicializacao"](instance, pop_size, rng, parameters["compatible"])
    validar_populacao(populacao, instance, parameters["compatible"])
    if verbose:
        print(f"População inicial criada com {len(populacao)} indivíduos.")

    # avaliação inicial
    for ind in populacao:
        if ind.fitness is None:
            avaliar_e_registrar(ind)

    populacao.sort(key=lambda ind: ind.fitness)
    assert best is not None
    melhor_fitness_ref = best.fitness

    total_crossovers = 0
    total_mutacoes = 0
    geracoes_sem_melhora = 0
    geracoes_executadas = 0
    descendentes_geracao_parcial = 0
    historico_melhor: list[float] = [best.fitness]
    motivo_encerramento = "limite_geracoes"

    if max_evaluations is not None and taxa_crossover == taxa_mutacao == 0:
        motivo_encerramento = "sem_novas_avaliacoes"
        n_geracoes = 0
    elif avaliacoes_efetivas == max_evaluations:
        motivo_encerramento = "limite_avaliacoes"
        n_geracoes = 0

    # laço principal de evolução
    for gen in range(1, n_geracoes + 1):
        if time_limit is not None and (time.perf_counter() - inicio_tempo) >= time_limit:
            motivo_encerramento = "limite_tempo"
            break

        fitness_anterior = best.fitness
        nova_prole: list[Individuo] = []

        # etapa 1: reprodução (seleção, cross-over, mutação)
        while len(nova_prole) < n_prole_alvo and avaliacoes_efetivas != max_evaluations:
            pai1 = selecionar(populacao, rng)
            pai2 = selecionar(populacao, rng)

            if rng.random() < taxa_crossover:
                filho1, filho2 = cruzar(pai1, pai2, rng)
                total_crossovers += 1
            else:
                filho1 = pai1.clonar()
                filho2 = pai2.clonar()

            for filho in (filho1, filho2):
                if rng.random() < taxa_mutacao:
                    mutar(filho, pools_validos, rng)
                    total_mutacoes += 1
                if filho.fitness is None:
                    avaliar_e_registrar(filho)
                nova_prole.append(filho)
                if len(nova_prole) >= n_prole_alvo or avaliacoes_efetivas == max_evaluations:
                    break

        if len(nova_prole) < n_prole_alvo:
            descendentes_geracao_parcial = len(nova_prole)
            motivo_encerramento = "limite_avaliacoes"
            break

        # etapa 2: substituição (elite, nova prole, piores para diversidade)
        populacao = substituir(populacao, nova_prole, n_elite, n_piores_mantidos)

        # etapa 3: ordenação da nova geração e controle de estagnação
        populacao.sort(key=lambda ind: ind.fitness)
        geracoes_executadas = gen
        fitness_geracao = populacao[0].fitness

        if fitness_geracao < fitness_anterior and melhor_fitness_ref - fitness_geracao > tol_melhora:
            melhor_fitness_ref = fitness_geracao
            geracoes_sem_melhora = 0
        else:
            geracoes_sem_melhora += 1

        historico_melhor.append(best.fitness)

        if avaliacoes_efetivas == max_evaluations:
            motivo_encerramento = "limite_avaliacoes"
            break
        if max_sem_melhora is not None and geracoes_sem_melhora >= max_sem_melhora:
            motivo_encerramento = "estagnacao"
            break

    tempo_total = time.perf_counter() - inicio_tempo
    orcamento_cumprido = None if max_evaluations is None else avaliacoes_efetivas == max_evaluations

    if verbose:
        if motivo_encerramento == "limite_tempo":
            print(f"Limite de tempo ({time_limit}s) atingido na geração {geracoes_executadas}.")
        elif motivo_encerramento == "estagnacao":
            print(f"Parada antecipada na geração {geracoes_executadas}: "
                  f"{max_sem_melhora} gerações sem melhora > {tol_melhora}.")
        inspecionar(best, instance, parameters)
        print(f"Avaliações efetivas: {avaliacoes_efetivas}")
        print(f"Tempo de execução: {tempo_total:.6f} s")
        convergencia = "sem solução factível" if tempo_convergencia is None else f"{tempo_convergencia:.6f} s"
        print(f"Tempo de convergência: {convergencia}")
        print(f"Motivo de encerramento: {motivo_encerramento}")
        if orcamento_cumprido is not None:
            print(f"Orçamento cumprido: {'sim' if orcamento_cumprido else 'não'}")

    inspecao = construir_inspecao_solucao(best, instance, parameters, **decoders)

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
        "avaliacoes_efetivas": avaliacoes_efetivas,
        "melhor_factivel": melhor_factivel,
        "tempo_convergencia": tempo_convergencia,
        "motivo_encerramento": motivo_encerramento,
        "orcamento_cumprido": orcamento_cumprido,
        "descendentes_geracao_parcial": descendentes_geracao_parcial,
        "inspecao": inspecao,
    }

    return result
