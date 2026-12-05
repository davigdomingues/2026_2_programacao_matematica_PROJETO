"""Coordenacao do ciclo evolutivo e fachada publica do Algoritmo Genetico."""

from __future__ import annotations

from functools import partial
import random
import time
from typing import Any

from .configuracao import configuracao_padrao, resolver_configuracao
from .decoder import (
    avaliar_individuo,
    best_fit,
    calcular_fitness,
    construir_inspecao_solucao,
    decodificar_solucao,
    decodificar_temporal,
    first_fit,
    inspecionar_solucao,
)
from .model import Instance, model_parameters, validate_time_limit
from .operators import (
    cruzar_individuos,
    mutar_individuo,
    order_crossover_multiset,
    order_crossover_unico,
    selecao_torneio,
    substituir_populacao,
)
from .representation import (
    EvalContext,
    Individuo,
    build_eval_context,
    criar_populacao,
    validar_populacao,
)

__all__ = [
    "EvalContext",
    "Individuo",
    "avaliar_individuo",
    "best_fit",
    "build_eval_context",
    "calcular_fitness",
    "construir_inspecao_solucao",
    "criar_populacao",
    "cruzar_individuos",
    "decodificar_solucao",
    "decodificar_temporal",
    "first_fit",
    "inspecionar_solucao",
    "mutar_individuo",
    "order_crossover_multiset",
    "order_crossover_unico",
    "run_genetic",
    "selecao_torneio",
    "substituir_populacao",
    "validar_populacao",
]


def _validate_run_params(
    pop_size: int,
    n_geracoes: int,
    tol_melhora: float,
    max_sem_melhora: int | None,
    max_evaluations: int | None,
) -> None:
    """Valida parametros de controle de parada antes de iniciar a busca."""
    if n_geracoes < 0:
        raise ValueError("n_geracoes deve ser nao negativo.")
    if tol_melhora < 0:
        raise ValueError("tol_melhora deve ser nao negativo.")
    if max_sem_melhora is not None and (type(max_sem_melhora) is not int or max_sem_melhora < 1):
        raise ValueError("max_sem_melhora deve ser um inteiro positivo ou None.")
    if max_evaluations is not None and (
        type(max_evaluations) is not int or max_evaluations < pop_size
    ):
        raise ValueError(f"max_evaluations deve ser um inteiro de pelo menos {pop_size}.")


def run_genetic(
    instance: Instance,
    configuracao: dict[str, Any] | None = None,
    *,
    time_limit: float | None = 180.0,
    n_geracoes: int = 10000,
    tol_melhora: float = 1e-6,
    max_sem_melhora: int | None = 150,
    seed: int = 42,
    max_evaluations: int | None = None,
    verbose: bool = False,
) -> dict[str, Any]:
    """Executa o ciclo geracional do Algoritmo Genetico sobre uma instancia."""
    validate_time_limit(time_limit)
    cfg = configuracao if configuracao is not None else configuracao_padrao()
    funcoes, n_elite, n_piores_mantidos = resolver_configuracao(cfg)
    pop_size = cfg["pop_size"]
    _validate_run_params(pop_size, n_geracoes, tol_melhora, max_sem_melhora, max_evaluations)

    inicio_tempo = time.perf_counter()
    n_prole_alvo = pop_size - n_elite - n_piores_mantidos
    taxa_crossover = cfg["cruzamento"]["taxa"]
    mutacao = cfg["mutacao"]
    taxa_mutacao = mutacao["taxa"]

    decoders = {
        "decoder_temporal": funcoes["decoder_temporal"],
        "decoder_espacial": funcoes["decoder_espacial"],
    }
    avaliar = partial(avaliar_individuo, **decoders, fitness=funcoes["fitness"])
    selecionar = partial(funcoes["selecao"], k=cfg["selecao"]["k"])
    cruzar = funcoes["cruzamento"]
    mutar = partial(
        funcoes["mutacao"],
        prob_classes=mutacao["classes"],
        prob_temporal=mutacao["temporal"],
        prob_espacial=mutacao["espacial"],
    )
    substituir = funcoes["substituicao"]

    parameters = model_parameters(instance)
    ctx = build_eval_context(instance, parameters)
    rng = random.Random(seed)
    pools_validos = ctx.pools_validos

    avaliacoes_efetivas = 0
    best: Individuo | None = None
    melhor_factivel: Individuo | None = None
    tempo_convergencia: float | None = None
    geracao_convergencia: int | None = None
    geracao_atual = 0

    def avaliar_e_registrar(ind: Individuo) -> None:
        nonlocal avaliacoes_efetivas, best, melhor_factivel, tempo_convergencia, geracao_convergencia

        fitness = avaliar(ind, instance, parameters, ctx)
        avaliacoes_efetivas += 1
        if ind.factivel and (melhor_factivel is None or fitness < melhor_factivel.fitness):
            tempo_convergencia = time.perf_counter() - inicio_tempo
            geracao_convergencia = geracao_atual
            melhor_factivel = ind.clonar()
        if best is None or fitness < best.fitness:
            best = ind.clonar()

    populacao = funcoes["inicializacao"](instance, pop_size, rng, parameters["compatible"], ctx)
    validar_populacao(populacao, instance, parameters["compatible"])
    if verbose:
        print(f"População inicial criada com {len(populacao)} indivíduos.")

    for ind in populacao:
        if ind.fitness is None:
            avaliar_e_registrar(ind)

    populacao.sort(key=lambda ind: ind.fitness if ind.fitness is not None else float("inf"))
    assert best is not None
    melhor_fitness_ref = best.fitness if best.fitness is not None else float("inf")

    total_crossovers = 0
    total_mutacoes = 0
    geracoes_sem_melhora = 0
    geracoes_executadas = 0
    descendentes_geracao_parcial = 0
    historico_melhor: list[float] = [melhor_fitness_ref]
    motivo_encerramento = "limite_geracoes"

    if max_evaluations is not None and taxa_crossover == taxa_mutacao == 0:
        motivo_encerramento = "sem_novas_avaliacoes"
        n_geracoes = 0
    elif avaliacoes_efetivas == max_evaluations:
        motivo_encerramento = "limite_avaliacoes"
        n_geracoes = 0

    for gen in range(1, n_geracoes + 1):
        if time_limit is not None and (time.perf_counter() - inicio_tempo) >= time_limit:
            motivo_encerramento = "limite_tempo"
            break

        geracao_atual = gen
        fitness_anterior = best.fitness if best.fitness is not None else float("inf")
        factivel_anterior = best.factivel
        nova_prole: list[Individuo] = []

        while len(nova_prole) < n_prole_alvo and avaliacoes_efetivas != max_evaluations:
            pai1 = selecionar(populacao, rng)
            pai2 = selecionar(populacao, rng)

            if rng.random() < taxa_crossover:
                filho1, filho2 = cruzar(pai1, pai2, rng, ctx)
                total_crossovers += 1
            else:
                filho1 = pai1.clonar()
                filho2 = pai2.clonar()

            for filho in (filho1, filho2):
                if rng.random() < taxa_mutacao:
                    mutar(filho, pools_validos, rng, ctx)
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

        populacao = substituir(populacao, nova_prole, n_elite, n_piores_mantidos)
        populacao.sort(key=lambda ind: ind.fitness if ind.fitness is not None else float("inf"))
        geracoes_executadas = gen
        melhor_geracao = populacao[0]
        fitness_geracao = melhor_geracao.fitness if melhor_geracao.fitness is not None else float("inf")

        atingiu_factibilidade = melhor_geracao.factivel and not factivel_anterior
        melhoria_significativa = (
            fitness_geracao < fitness_anterior
            and (melhor_fitness_ref - fitness_geracao) > tol_melhora
        ) or atingiu_factibilidade

        if melhoria_significativa:
            melhor_fitness_ref = fitness_geracao
            geracoes_sem_melhora = 0
        else:
            geracoes_sem_melhora += 1

        historico_melhor.append(best.fitness if best.fitness is not None else float("inf"))

        if avaliacoes_efetivas == max_evaluations:
            motivo_encerramento = "limite_avaliacoes"
            break
        if max_sem_melhora is not None and geracoes_sem_melhora >= max_sem_melhora:
            motivo_encerramento = "estagnacao"
            break

    tempo_total = time.perf_counter() - inicio_tempo
    orcamento_cumprido = None if max_evaluations is None else avaliacoes_efetivas == max_evaluations

    if best.factivel:
        verif = decodificar_solucao(best, instance, parameters, ctx, **decoders)
        assert verif["factivel"], "Divergencia de viabilidade entre avaliacao rapida e decodificador."
        assert abs(float(best.R) - verif["R"]) <= 1e-9
        assert abs(float(best.M) - verif["M"]) <= 1e-9
        assert abs(float(best.F) - verif["F"]) <= 1e-9
        assert abs(float(best.fitness) - verif["objective"]) <= 1e-9

    if verbose:
        if motivo_encerramento == "limite_tempo":
            print(f"Limite de tempo ({time_limit}s) atingido na geração {geracoes_executadas}.")
        elif motivo_encerramento == "estagnacao":
            print(
                f"Parada antecipada na geração {geracoes_executadas}: "
                f"{max_sem_melhora} gerações sem melhora > {tol_melhora}."
            )
        inspecionar_solucao(best, instance, parameters, **decoders)
        print(f"Avaliações efetivas: {avaliacoes_efetivas}")
        print(f"Tempo de execução: {tempo_total:.6f} s")
        convergencia = "sem solução factível" if tempo_convergencia is None else f"{tempo_convergencia:.6f} s"
        print(f"Tempo de convergência: {convergencia}")
        print(f"Motivo de encerramento: {motivo_encerramento}")
        if orcamento_cumprido is not None:
            print(f"Orçamento cumprido: {'sim' if orcamento_cumprido else 'não'}")

    inspecao = construir_inspecao_solucao(best, instance, parameters, **decoders)

    return {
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
        "geracao_convergencia": geracao_convergencia,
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
