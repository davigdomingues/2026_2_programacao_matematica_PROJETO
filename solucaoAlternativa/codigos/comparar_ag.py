"""Compara duas configurações do AG por avaliações efetivas."""

from __future__ import annotations

import sys
from collections import Counter
from itertools import product
from math import isclose
from pathlib import Path
from random import Random
from statistics import mean, stdev
from typing import NamedTuple

try:
    from .configuracao import carregar_configuracao, resolver_configuracao
    from .data_loader import load_instance
    from .geneticAlg import run_genetic
    from .model import Instance, model_parameters
except ImportError:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from codigos.configuracao import carregar_configuracao, resolver_configuracao
    from codigos.data_loader import load_instance
    from codigos.geneticAlg import run_genetic
    from codigos.model import Instance, model_parameters

RAIZ = Path(__file__).resolve().parents[1]

CONFIG_A = RAIZ / "configuracoes" / "baseline.json"
CONFIG_B = RAIZ / "configuracoes" / "sem_elitismo.json"

SEMENTES = range(601, 631)
ORCAMENTO = 3000

# Referências certificadas
OTIMOS = {
    "grande_porte_acima_licenca": 0.7290064102564102,
    "grande_porte_denso": 0.5091717022844511,
    "grande_porte_otimo": 0.8174812030075187,
    "grande_porte_subotimo_tempo": 0.5757046645048641,
    "instancia_exemplo": 0.7349462365591397,
    "viavel_fronteira_capacidade": 0.9,
    "viavel_reuso_temporal": 0.575,
    "viavel_tradeoff_ponderado": 0.5184171815239775,
}
INVIAVEIS = {
    "inviavel_bloco_maior_que_regiao",
    "inviavel_capacidade_sram",
    "inviavel_indivisibilidade_pool",
    "inviavel_limite_pools",
    "inviavel_segregacao_categorias",
}
INVIAVEIS_ESTRUTURAIS = {"inviavel_duracao_horizonte", "inviavel_sem_pool_compativel"}
TOL_OTIMO = 1e-9


class Busca(NamedTuple):
    avaliacoes: int
    completa: bool
    motivo: str
    tempo: float
    convergencia: float | None
    valores: tuple[int, int, int, float] | None
    falha_validacao: str | None


def validar_certificado(
    instance: Instance, certificado: dict
) -> tuple[int, int, int, float]:
    classes = certificado["classes"]
    inicios = certificado["inicios"]
    instalados = {}
    categorias = {}
    bytes_regiao = [0] * len(instance.regions)

    for pool, regiao, blocos in certificado["instalacoes"]:
        if (
            type(pool) is not int or pool not in instance.pools or pool in instalados
            or type(regiao) is not int or regiao not in instance.regions
            or type(blocos) is not int or blocos < 1
        ):
            raise ValueError("Instalação inválida ou pool dividido entre regiões.")
        categoria = instance.category[pool]
        if categorias.setdefault(regiao, categoria) != categoria:
            raise ValueError("Categorias distintas na mesma região.")
        instalados[pool] = blocos
        bytes_regiao[regiao] += instance.block_size[pool] * blocos
        if bytes_regiao[regiao] > instance.region_capacity[regiao]:
            raise ValueError("Capacidade da região excedida.")

    if instance.max_pools is not None and len(instalados) > instance.max_pools:
        raise ValueError("Limite de pools excedido.")
    if len(classes) != len(instance.operations) or len(inicios) != len(instance.operations):
        raise ValueError("Esperada uma classe e uma lista de inícios por tipo.")

    ocupacao = {pool: [0] * instance.horizon for pool in instalados}
    F = 0
    for op, pool in enumerate(classes):
        if (
            type(pool) is not int or pool not in instalados
            or instance.block_size[pool] < instance.memory[op]
            or instance.category[pool] != instance.operation_category[op]
        ):
            raise ValueError("Pool exigido ausente ou incompatível.")
        if len(inicios[op]) != instance.demand[op]:
            raise ValueError("Demanda da operação incorreta.")
        duracao = instance.duration[op]
        for inicio in inicios[op]:
            if type(inicio) is not int or not 0 <= inicio <= instance.horizon - duracao:
                raise ValueError("Início fora do horizonte.")
            for periodo in range(inicio, inicio + duracao):
                ocupacao[pool][periodo] += 1
                if ocupacao[pool][periodo] > instalados[pool]:
                    raise ValueError("Ocupação simultânea excede os blocos instalados.")
        F += instance.demand[op] * (instance.block_size[pool] - instance.memory[op])

    R = sum(instance.region_capacity[regiao] for regiao in categorias)
    M = sum(bytes_regiao)
    capacidade = sum(instance.region_capacity)
    maior_bloco = max(instance.block_size)
    limite_fragmentacao = max(1, sum(
        demanda * (maior_bloco - memoria)
        for demanda, memoria in zip(instance.demand, instance.memory)
    ))
    w_R, w_M, w_F = instance.weights
    objetivo = w_R * R / capacidade + w_M * M / capacidade + w_F * F / limite_fragmentacao
    return R, M, F, objetivo


def verificar_individuo(instancia, individuo, funcoes):
    parametros = model_parameters(instancia)
    _, cronograma, blocos = funcoes["decoder_temporal"](individuo, instancia, parametros)
    instalacoes, _, _, _ = funcoes["decoder_espacial"](individuo, instancia, parametros, blocos)

    classes = individuo.pool_chromo
    inicios = [[] for _ in instancia.operations]
    for pool, execucoes in cronograma.items():
        for op, inicio, fim in execucoes:
            if (type(op) is not int or op not in instancia.operations
                    or classes[op] != pool or fim != inicio + instancia.duration[op]):
                raise ValueError("Execução incompatível com a associação ou a duração.")
            inicios[op].append(inicio)

    valores = validar_certificado(instancia, {
        "classes": classes,
        "inicios": inicios,
        "instalacoes": [
            (pool, regiao, n_blocos)
            for regiao, instalados in enumerate(instalacoes)
            for pool, n_blocos, _ in instalados
        ],
    })
    r, m, f, objetivo = valores
    if (r, m, f) != (individuo.R, individuo.M, individuo.F):
        raise ValueError("R, M ou F divergem do certificado.")
    if not isclose(objetivo, individuo.fitness, rel_tol=0, abs_tol=TOL_OTIMO):
        raise ValueError("O objetivo diverge do certificado.")
    return valores


def buscar(instancia, configuracao, funcoes, semente):
    resultado = run_genetic(
        instancia, configuracao, seed=semente, max_evaluations=ORCAMENTO,
        time_limit=None, max_sem_melhora=None, verbose=False,
    )
    valores = falha = None
    if resultado["melhor_factivel"] is not None:
        try:
            valores = verificar_individuo(instancia, resultado["melhor_factivel"], funcoes)
        except Exception as erro:
            falha = str(erro) or type(erro).__name__

    avaliacoes = resultado["avaliacoes_efetivas"]
    return Busca(
        avaliacoes,
        resultado["orcamento_cumprido"] and avaliacoes == ORCAMENTO,
        resultado["motivo_encerramento"],
        resultado["tempo_execucao"],
        resultado["tempo_convergencia"],
        valores,
        falha,
    )


def numero(valor, casas=6):
    if valor is None:
        return "-"
    return f"{round(valor, casas) + 0.0:.{casas}f}"


def media(valores):
    return mean(valores) if valores else None


def desvio(valores):
    return stdev(valores) if len(valores) > 1 else None


def resumir_instancia(buscas, otimo):
    completas = [b for b in buscas if b.completa]
    factiveis = [b for b in completas if b.valores is not None]
    melhor = min((b.valores for b in factiveis), key=lambda valores: valores[3], default=None)
    objetivos = [b.valores[3] for b in factiveis]
    objetivo_medio = media(objetivos)
    gap = None if objetivo_medio is None or otimo in (None, 0) else 100 * (objetivo_medio - otimo) / otimo
    return {
        "Melhor objetivo": numero(melhor[3] if melhor else None),
        "R (melhor)": str(melhor[0]) if melhor else "-",
        "M (melhor)": str(melhor[1]) if melhor else "-",
        "F (melhor)": str(melhor[2]) if melhor else "-",
        "Objetivo médio": numero(objetivo_medio),
        "DP amostral do objetivo": numero(desvio(objetivos)),
        "Gap da média (%)": numero(gap, 3),
        "Tempo médio (s)": numero(media([b.tempo for b in completas]), 3),
        "Conv. média (s)": numero(media([b.convergencia for b in factiveis]), 3),
        "Factíveis / completas": f"{len(factiveis)}/{len(completas)}",
    }


def resumir_geral(buscas_com_otimo):
    completas = [(b, otimo) for b, otimo in buscas_com_otimo if b.completa]
    factiveis = [(b, otimo) for b, otimo in completas if b.valores is not None]
    gaps = [100 * (b.valores[3] - otimo) / otimo for b, otimo in factiveis if otimo != 0]
    otimos = sum(isclose(b.valores[3], otimo, rel_tol=0, abs_tol=TOL_OTIMO) for b, otimo in factiveis)
    percentual = f" ({len(factiveis) / len(completas):.3%})" if completas else ""
    return {
        "Factíveis / completas": f"{len(factiveis)}/{len(completas)}{percentual}",
        "Gap médio (%)": numero(media(gaps), 3),
        "DP amostral do gap (p.p.)": numero(desvio(gaps)),
        "Buscas com gap calculado": str(len(gaps)),
        "Ótimos / factíveis com referência": f"{otimos}/{len(factiveis)}",
        "Tempo médio (s)": numero(media([b.tempo for b, _ in completas]), 3),
        "Conv. média (s)": numero(media([b.convergencia for b, _ in factiveis]), 3),
    }


def diagnosticos(buscas, erros, rejeitadas):
    incompletas = [b for b in buscas if not b.completa]
    return {
        "Buscas previstas": str(len(buscas) + erros + rejeitadas),
        "Sem solução (completas)": str(sum(
            b.completa and b.valores is None and b.falha_validacao is None for b in buscas
        )),
        "Orçamento incompleto": str(len(incompletas)),
        "Falhas de validação (completas)": str(sum(
            b.completa and b.falha_validacao is not None for b in buscas
        )),
        "Falhas de validação (incompletas)": str(sum(
            b.falha_validacao is not None for b in incompletas
        )),
        "Entradas rejeitadas": str(rejeitadas),
        "Erros de execução ou leitura": str(erros),
    }


def tabela(nomes, colunas):
    linhas = [("Indicador", *nomes)]
    linhas.extend((campo, colunas[0][campo], colunas[1][campo]) for campo in colunas[0])
    larguras = [max(map(len, coluna)) for coluna in zip(*linhas)]
    for i, (rotulo, a, b) in enumerate(linhas):
        print(f"{rotulo:<{larguras[0]}} | {a:>{larguras[1]}} | {b:>{larguras[2]}}")
        if i == 0:
            print("-+-".join("-" * largura for largura in larguras))


def main():
    try:
        configs = [carregar_configuracao(caminho) for caminho in (CONFIG_A, CONFIG_B)]
    except (OSError, ValueError) as erro:
        print(f"Falha ao carregar as configurações: {erro}")
        return 1

    nomes = [cfg["nome"] for cfg in configs]
    funcoes = [resolver_configuracao(cfg)[0] for cfg in configs]
    caminhos = sorted((RAIZ / "dados").glob("*.json"))
    instancias, rejeicoes, erros_leitura = {}, {}, {}
    buscas = {p.stem: ([], []) for p in caminhos}
    erros = {p.stem: (Counter(), Counter()) for p in caminhos}
    for caminho in caminhos:
        try:
            instancias[caminho.stem] = load_instance(caminho)
        except (ValueError, KeyError, TypeError) as erro:
            rejeicoes[caminho.stem] = str(erro)
        except Exception as erro:
            erros_leitura[caminho.stem] = str(erro)

    rng = Random("comparar_ag:ordem")
    pares = list(product(instancias, SEMENTES))
    rng.shuffle(pares)
    for nome, semente in pares:
        ordem = [0, 1]
        rng.shuffle(ordem)
        for i in ordem:
            try:
                buscas[nome][i].append(buscar(instancias[nome], configs[i], funcoes[i], semente))
            except Exception as erro:
                erros[nome][i][f"{type(erro).__name__}: {erro}"] += 1

    for caminho in caminhos:
        nome = caminho.stem
        otimo = OTIMOS.get(nome)
        if nome in rejeicoes and nome in INVIAVEIS_ESTRUTURAIS:
            titulo = "inviável estrutural (entrada rejeitada pelo carregador)"
        elif nome in rejeicoes:
            titulo = "entrada rejeitada pelo carregador"
        elif nome in erros_leitura:
            titulo = "erro de leitura"
        elif nome in INVIAVEIS:
            titulo = "inviável comprovada"
        elif otimo is not None:
            titulo = f"ótimo {numero(otimo)}"
        else:
            titulo = "ótimo desconhecido"
        print(f"\n{nome} | {titulo}")
        colunas = [
            resumir_instancia(buscas[nome][i], otimo) | diagnosticos(
                buscas[nome][i],
                total_erros(erros[nome][i], nome in erros_leitura),
                len(SEMENTES) if nome in rejeicoes else 0,
            )
            for i in range(2)
        ]
        tabela(nomes, colunas)
        if nome in rejeicoes or nome in erros_leitura:
            print(rejeicoes.get(nome, erros_leitura.get(nome)))
        for i, grupo in enumerate(buscas[nome]):
            detalhes = erros[nome][i].copy()
            detalhes.update(
                f"validação ({'completa' if b.completa else 'incompleta'}): {b.falha_validacao}"
                for b in grupo if b.falha_validacao is not None
            )
            detalhes.update(
                f"orçamento incompleto ({b.motivo}, {b.avaliacoes}/{ORCAMENTO} avaliações)"
                for b in grupo if not b.completa
            )
            if detalhes:
                print(f"{nomes[i]} | " + " | ".join(f"{n}x {texto}" for texto, n in detalhes.items()))

    viaveis = [nome for nome in buscas if nome in OTIMOS]
    colunas = []
    for i in range(2):
        com_otimo = [(b, OTIMOS[nome]) for nome in viaveis for b in buscas[nome][i]]
        colunas.append(resumir_geral(com_otimo) | diagnosticos(
            [b for b, _ in com_otimo],
            sum(total_erros(erros[nome][i], nome in erros_leitura) for nome in viaveis),
            len(SEMENTES) * sum(nome in rejeicoes for nome in viaveis),
        ))
    print("\nSíntese geral | instâncias comprovadamente viáveis")
    tabela(nomes, colunas)
    print(f"Métricas sob {ORCAMENTO} avaliações. Validação externa do melhor factível retornado em cada busca.")
    return 0


def total_erros(erros, falha_leitura):
    return len(SEMENTES) if falha_leitura else sum(erros.values())


if __name__ == "__main__":
    raise SystemExit(main())
