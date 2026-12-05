"""Fachada de compatibilidade para estruturas, decodificadores e operadores do AG."""

from __future__ import annotations

from .decoder import (
    avaliar_individuo,
    best_fit,
    calcular_fitness,
    calcular_fitness_pools_exigidos,
    construir_inspecao_solucao,
    decodificar_solucao,
    decodificar_temporal,
    first_fit,
    inspecionar_solucao,
)
from .operators import (
    cruzar_individuos,
    cruzar_individuos_uniforme,
    mutar_individuo,
    mutar_individuo_simples,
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
    criar_populacao_aleatoria,
    validar_populacao,
)

__all__ = [
    "EvalContext",
    "Individuo",
    "avaliar_individuo",
    "best_fit",
    "build_eval_context",
    "calcular_fitness",
    "calcular_fitness_pools_exigidos",
    "construir_inspecao_solucao",
    "criar_populacao",
    "criar_populacao_aleatoria",
    "cruzar_individuos",
    "cruzar_individuos_uniforme",
    "decodificar_solucao",
    "decodificar_temporal",
    "first_fit",
    "inspecionar_solucao",
    "mutar_individuo",
    "mutar_individuo_simples",
    "order_crossover_multiset",
    "order_crossover_unico",
    "selecao_torneio",
    "substituir_populacao",
    "validar_populacao",
]
