"""Carregamento e selecao das implementacoes disponiveis do AG."""

from __future__ import annotations

from collections.abc import Callable
import json
from pathlib import Path
from typing import Any

from . import funcoes_ag as ag


def configuracao_padrao() -> dict[str, Any]:
    """Retorna a configuracao base otimizada para chamadas diretas sem arquivo JSON."""
    return {
        "nome": "A-S10",
        "pop_size": 100,
        "representacao": {
            "classes": "direta",
            "temporal": "global",
            "espacial": "ordem_pools",
        },
        "inicializacao": {"metodo": "hibrida"},
        "decodificacao": {"temporal": "guloso", "espacial": "best_fit"},
        "fitness": {"penalizacao": "deficit_composto"},
        "selecao": {"metodo": "torneio", "k": 3},
        "cruzamento": {"metodo": "categoria_ox", "taxa": 0.7},
        "mutacao": {
            "metodo": "consolidada",
            "taxa": 0.5,
            "classes": 0.55,
            "temporal": 0.6,
            "espacial": 0.45,
        },
        "substituicao": {
            "metodo": "elite_piores",
            "taxa_elitismo": 0.01,
            "taxa_piores": 0.1,
        },
        "extras": {},
    }


def carregar_configuracao(caminho: str | Path) -> dict[str, Any]:
    """Le e valida o JSON, mantendo os valores da configuracao original."""
    with Path(caminho).open(encoding="utf-8") as arquivo:
        configuracao = json.load(arquivo)
    resolver_configuracao(configuracao)
    return configuracao


def resolver_configuracao(configuracao: dict[str, Any]) -> tuple[dict[str, Callable], int, int]:
    """Valida a configuracao e retorna as funcoes e as quantidades de sobreviventes."""
    secoes = {
        "representacao": {"classes", "temporal", "espacial"},
        "inicializacao": {"metodo"},
        "decodificacao": {"temporal", "espacial"},
        "fitness": {"penalizacao"},
        "selecao": {"metodo", "k"},
        "cruzamento": {"metodo", "taxa"},
        "mutacao": {"metodo", "taxa", "classes", "temporal", "espacial"},
        "substituicao": {"metodo", "taxa_elitismo", "taxa_piores"},
        "extras": set(),
    }
    verificar_chaves(configuracao, secoes.keys() | {"nome", "pop_size"}, "configuração")
    for secao, chaves in secoes.items():
        verificar_chaves(configuracao[secao], chaves, secao)

    nome = configuracao["nome"]
    if not isinstance(nome, str) or not nome.strip():
        raise ValueError("nome deve ser um texto não vazio.")
    pop_size = configuracao["pop_size"]
    if type(pop_size) is not int or pop_size < 2:
        raise ValueError("pop_size deve ser um inteiro de pelo menos 2 indivíduos.")
    k = configuracao["selecao"]["k"]
    if type(k) is not int or k < 1:
        raise ValueError("selecao.k deve ser um inteiro positivo.")

    representacoes = {"classes": "direta", "temporal": "global", "espacial": "ordem_pools"}
    for campo, implementacao in representacoes.items():
        if configuracao["representacao"][campo] != implementacao:
            raise ValueError(f"representacao.{campo} deve ser {implementacao!r}.")

    probabilidades = {
        "cruzamento": ("taxa",),
        "mutacao": ("taxa", "classes", "temporal", "espacial"),
        "substituicao": ("taxa_elitismo", "taxa_piores"),
    }
    for secao, campos in probabilidades.items():
        for campo in campos:
            valor = configuracao[secao][campo]
            if type(valor) not in (int, float) or not 0 <= valor <= 1:
                raise ValueError(f"{secao}.{campo} deve ser um número entre 0 e 1.")

    substituicao = configuracao["substituicao"]
    taxa_elitismo = substituicao["taxa_elitismo"]
    taxa_piores = substituicao["taxa_piores"]
    n_elite = 0 if taxa_elitismo <= 0.0 else max(1, round(pop_size * taxa_elitismo))
    n_piores = 0 if taxa_piores <= 0.0 else max(1, round(pop_size * taxa_piores))
    if n_elite + n_piores >= pop_size:
        raise ValueError("A composição populacional deve reservar espaço para descendentes.")

    implementacoes = {
        "inicializacao": (
            "inicializacao",
            "metodo",
            {
                "hibrida": ag.criar_populacao,
                "aleatoria": ag.criar_populacao_aleatoria,
            },
        ),
        "decoder_temporal": ("decodificacao", "temporal", {"guloso": ag.decodificar_temporal}),
        "decoder_espacial": (
            "decodificacao",
            "espacial",
            {
                "best_fit": ag.best_fit,
                "first_fit": ag.first_fit,
            },
        ),
        "fitness": (
            "fitness",
            "penalizacao",
            {
                "deficit_composto": ag.calcular_fitness,
                "pools_exigidos": ag.calcular_fitness_pools_exigidos,
            },
        ),
        "selecao": ("selecao", "metodo", {"torneio": ag.selecao_torneio}),
        "cruzamento": (
            "cruzamento",
            "metodo",
            {
                "categoria_ox": ag.cruzar_individuos,
                "uniforme_ox": ag.cruzar_individuos_uniforme,
            },
        ),
        "mutacao": (
            "mutacao",
            "metodo",
            {
                "consolidada": ag.mutar_individuo,
                "simples": ag.mutar_individuo_simples,
            },
        ),
        "substituicao": ("substituicao", "metodo", {"elite_piores": ag.substituir_populacao}),
    }
    funcoes = {}
    for papel, (secao, campo, opcoes) in implementacoes.items():
        escolha = configuracao[secao][campo]
        if not isinstance(escolha, str) or escolha not in opcoes:
            raise ValueError(f"Implementação desconhecida em {secao}.{campo}: {escolha!r}.")
        funcoes[papel] = opcoes[escolha]

    return funcoes, n_elite, n_piores


def verificar_chaves(objeto: Any, esperadas: set[str], campo: str) -> None:
    if not isinstance(objeto, dict):
        raise ValueError(f"{campo} deve ser um objeto JSON.")
    if objeto.keys() != esperadas:
        raise ValueError(
            f"Campos inválidos em {campo}. Esperados: {', '.join(sorted(esperadas)) or 'nenhum'}."
        )
