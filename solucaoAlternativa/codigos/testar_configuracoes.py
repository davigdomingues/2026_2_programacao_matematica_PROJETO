"""Etapa 5B: compara as oito configurações sem repetir o baseline."""

from __future__ import annotations

import csv
import sys
from collections import Counter
from contextlib import redirect_stdout
from datetime import datetime, timedelta
from io import StringIO
from itertools import product
from pathlib import Path
from random import Random
from time import perf_counter

try:
    from . import comparar_ag as comp
except ImportError:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from codigos import comparar_ag as comp

RAIZ = Path(__file__).resolve().parents[1]
CONFIGS = [
    "baseline", "mutacao_baixa", "mutacao_alta", "cruzamento_reduzido",
    "sem_elitismo", "sem_piores", "explotativo", "exploratorio",
]
SEMENTES = range(601, 631)
ORCAMENTO = 3000
DIFICEIS = {"grande_porte_denso", "grande_porte_otimo", "grande_porte_subotimo_tempo"}
CAMPOS_CSV = (
    "instancia", "configuracao", "seed", "orcamento_solicitado", "avaliacoes_efetivas",
    "orcamento_cumprido", "motivo_encerramento", "factivel", "melhor_objetivo",
    "R", "M", "F", "otimo_referencia", "gap_percentual", "tempo_execucao",
    "tempo_convergencia", "status", "mensagem",
)


def tabela(cabecalho, linhas):
    linhas = [cabecalho, *linhas]
    larguras = [max(map(len, coluna)) for coluna in zip(*linhas)]
    for i, linha in enumerate(linhas):
        print(" | ".join(f"{v:>{w}}" if j else f"{v:<{w}}"
                         for j, (v, w) in enumerate(zip(linha, larguras))))
        if i == 0:
            print("-+-".join("-" * w for w in larguras))


def criar_diretorio_resultados():
    pasta = RAIZ / "resultados"
    pasta.mkdir(exist_ok=True)
    instante = datetime.now()
    while True:
        destino = pasta / instante.strftime("teste_%Y%m%d_%H%M%S")
        try:
            destino.mkdir()
        except FileExistsError:
            instante += timedelta(seconds=1)
        else:
            return destino


def linha_busca(nome, rotulo, seed, *, busca=None, status=None, mensagem=None):
    otimo = comp.OTIMOS.get(nome)
    linha = dict(instancia=nome, configuracao=rotulo, seed=seed,
                 orcamento_solicitado=ORCAMENTO, otimo_referencia=otimo,
                 status=status, mensagem=mensagem)
    if busca is None:
        return linha

    linha.update(avaliacoes_efetivas=busca.avaliacoes, orcamento_cumprido=busca.completa,
                 motivo_encerramento=busca.motivo, factivel=busca.valores is not None,
                 tempo_execucao=busca.tempo, mensagem=busca.falha_validacao)
    if not busca.completa:
        linha["status"] = "incompleta"
    elif busca.falha_validacao is not None:
        linha["status"] = "falha_validacao"
    else:
        linha["status"] = "concluida"
    if busca.valores is not None:
        r, m, f, objetivo = busca.valores
        linha.update(melhor_objetivo=objetivo, R=r, M=m, F=f, tempo_convergencia=busca.convergencia)
        if otimo is not None and otimo != 0:
            linha["gap_percentual"] = 100 * (objetivo - otimo) / otimo
    return linha


def ler_resultados(caminho_csv, nomes):
    # O resumo parte das linhas gravadas, inclusive após uma interrupção.
    indices = {rotulo: i for i, rotulo in enumerate(CONFIGS)}
    buscas = {(nome, i): [] for nome in nomes for i in indices.values()}
    erros = {chave: Counter() for chave in buscas}
    rejeitadas = Counter()
    processadas = 0
    with caminho_csv.open(encoding="utf-8", newline="") as arquivo:
        for linha in csv.DictReader(arquivo):
            if None in linha.values():
                break  # Última linha, se a escrita foi interrompida.
            chave = linha["instancia"], indices[linha["configuracao"]]
            status = linha["status"]
            if status == "rejeitada":
                rejeitadas[chave] += 1
            elif status in ("erro_leitura", "erro_execucao"):
                erros[chave][linha["mensagem"]] += 1
                processadas += status == "erro_execucao"
            else:
                valores = None
                if linha["melhor_objetivo"]:
                    valores = (int(linha["R"]), int(linha["M"]), int(linha["F"]),
                               float(linha["melhor_objetivo"]))
                buscas[chave].append(comp.Busca(
                    int(linha["avaliacoes_efetivas"]), linha["orcamento_cumprido"] == "True",
                    linha["motivo_encerramento"], float(linha["tempo_execucao"]),
                    float(linha["tempo_convergencia"]) if linha["tempo_convergencia"] else None,
                    valores, linha["mensagem"] or None,
                ))
                processadas += 1
    return buscas, erros, rejeitadas, processadas


def apresentar_tabelas(nomes, buscas, erros, rejeicoes, erros_leitura, rejeitadas):
    def diagnostico(nome, i):
        return comp.diagnosticos(
            buscas[nome, i], sum(erros[nome, i].values()), rejeitadas[nome, i],
        )

    def detalhes(nome, i):
        grupo = buscas[nome, i]
        mensagens = erros[nome, i].copy() if nome not in erros_leitura else Counter()
        mensagens.update(f"validação: {b.falha_validacao}" for b in grupo if b.falha_validacao is not None)
        mensagens.update(f"incompleta: {b.motivo} ({b.avaliacoes}/{ORCAMENTO})" for b in grupo if not b.completa)
        if nome in comp.INVIAVEIS or nome in comp.INVIAVEIS_ESTRUTURAIS:
            if any(b.valores is not None for b in grupo):
                mensagens["ATENÇÃO: certificado válido em instância classificada como inviável; revisar referência"] += 1
        if nome in comp.OTIMOS and any(b.valores is not None and b.valores[3] < comp.OTIMOS[nome] - comp.TOL_OTIMO for b in grupo):
            mensagens["ATENÇÃO: objetivo abaixo do ótimo de referência; revisar certificado/referência"] += 1
        if mensagens:
            print(f"{CONFIGS[i]}: " + " | ".join(f"{n}x {msg}" for msg, n in mensagens.items()))

    esperadas = set(comp.OTIMOS) | comp.INVIAVEIS | comp.INVIAVEIS_ESTRUTURAIS
    if esperadas - set(nomes):
        print("ATENÇÃO: casos históricos ausentes: " + ", ".join(sorted(esperadas - set(nomes))))
    for nome in nomes:
        otimo = comp.OTIMOS.get(nome)
        if nome in rejeicoes:
            titulo = "inviável estrutural (rejeitada)" if nome in comp.INVIAVEIS_ESTRUTURAIS else "entrada rejeitada"
        elif nome in erros_leitura:
            titulo = "erro de leitura"
        elif nome in comp.INVIAVEIS:
            titulo = "inviável comprovada"
        elif nome in comp.INVIAVEIS_ESTRUTURAIS:
            titulo = "ATENÇÃO: entrada estruturalmente inviável foi aceita"
        else:
            titulo = f"ótimo {otimo:.12g}" if otimo is not None else "ótimo desconhecido"
        print(f"\n{nome} - {titulo}")
        linhas = []
        for i, rotulo in enumerate(CONFIGS):
            r = comp.resumir_instancia(buscas[nome, i], otimo)
            d = diagnostico(nome, i)
            linhas.append([rotulo, r["Melhor objetivo"], r["R (melhor)"], r["M (melhor)"], r["F (melhor)"],
                           r["Objetivo médio"] + " ± " + r["DP amostral do objetivo"], r["Gap da média (%)"],
                           r["Tempo médio (s)"], r["Conv. média (s)"], r["Factíveis / completas"],
                           d["Orçamento incompleto"], d["Falhas de validação (completas)"],
                           d["Falhas de validação (incompletas)"], d["Entradas rejeitadas"], d["Erros de execução ou leitura"]])
        tabela(["Configuração", "Melhor", "R", "M", "F", "Média ± DP", "Gap %", "Tempo s", "Conv. s",
                "Fact./compl.", "Incompl.", "Falha val. C", "Falha val. I", "Rejeit.", "Erros"], linhas)
        if nome in rejeicoes or nome in erros_leitura:
            print(rejeicoes.get(nome, erros_leitura.get(nome)))
        for i in range(len(CONFIGS)):
            detalhes(nome, i)

    for titulo, conjunto in [("Síntese geral - instâncias viáveis", set(comp.OTIMOS)),
                             ("Síntese - três instâncias difíceis", DIFICEIS)]:
        casos = [nome for nome in nomes if nome in conjunto]
        print(f"\n{titulo} ({len(casos)} casos, {len(casos) * len(SEMENTES)} buscas previstas por configuração)")
        linhas = []
        for i, rotulo in enumerate(CONFIGS):
            pares_otimo = [(b, comp.OTIMOS[nome]) for nome in casos for b in buscas[nome, i]]
            r = comp.resumir_geral(pares_otimo)
            ds = [diagnostico(nome, i) for nome in casos]
            def soma(campo):
                return str(sum(int(d[campo]) for d in ds))
            linhas.append([rotulo, r["Factíveis / completas"], r["Gap médio (%)"], r["DP amostral do gap (p.p.)"],
                           r["Ótimos / factíveis com referência"], r["Tempo médio (s)"], r["Conv. média (s)"],
                           soma("Orçamento incompleto"), soma("Falhas de validação (completas)"),
                           soma("Falhas de validação (incompletas)"), soma("Entradas rejeitadas"), soma("Erros de execução ou leitura")])
        tabela(["Configuração", "Fact./compl.", "Gap %", "DP gap", "Ótimos/fact.", "Tempo s", "Conv. s",
                "Incompl.", "Falha val. C", "Falha val. I", "Rejeit.", "Erros"], linhas)
    print("\nC/I = orçamento completo/incompleto. Qualidade e convergência: somente factíveis validadas com orçamento completo.")
    print("Tempo médio: todas as buscas com orçamento completo. Validação externa fora do tempo de busca.")


def main():
    inicio = perf_counter()
    # buscar() usa o orçamento definido no módulo do comparador.
    comp.ORCAMENTO = ORCAMENTO
    configs = [comp.carregar_configuracao(RAIZ / "configuracoes" / f"{nome}.json")
               for nome in CONFIGS]
    funcoes = [comp.resolver_configuracao(cfg)[0] for cfg in configs]
    if any(cfg["pop_size"] > ORCAMENTO for cfg in configs):
        raise ValueError("Orçamento inferior ao tamanho de alguma população.")
    caminhos = sorted((RAIZ / "dados").glob("*.json"))
    if not caminhos:
        raise ValueError("Nenhuma instância JSON encontrada em dados/.")

    instancias, rejeicoes, erros_leitura = {}, {}, {}
    for caminho in caminhos:
        try:
            instancias[caminho.stem] = comp.load_instance(caminho)
        except (ValueError, KeyError, TypeError) as erro:
            rejeicoes[caminho.stem] = str(erro)
        except Exception as erro:
            erros_leitura[caminho.stem] = str(erro)

    rng = Random("comparar_ag:ordem")
    pares = list(product(instancias, SEMENTES))
    rng.shuffle(pares)
    total = len(pares) * len(configs)
    destino = criar_diretorio_resultados()
    caminho_csv = destino / "buscas.csv"
    print(f"{len(configs)} configurações | {len(instancias)} instâncias aceitas, "
          f"{len(rejeicoes)} rejeitadas, {len(erros_leitura)} erros de leitura | {len(SEMENTES)} sementes | "
          f"{ORCAMENTO} avaliações por busca | {total} buscas executáveis", flush=True)

    interrompido = False
    processadas = largura = 0
    try:
        with caminho_csv.open("x", encoding="utf-8", newline="") as arquivo:
            escritor = csv.DictWriter(arquivo, fieldnames=CAMPOS_CSV)
            escritor.writeheader()
            arquivo.flush()

            def gravar(linha):
                escritor.writerow(linha)
                arquivo.flush()

            entradas_sem_busca = ((rejeicoes, "rejeitada"), (erros_leitura, "erro_leitura"))
            for entradas, status in entradas_sem_busca:
                for (nome, mensagem), rotulo, seed in product(entradas.items(), CONFIGS, SEMENTES):
                    gravar(linha_busca(nome, rotulo, seed, status=status, mensagem=mensagem))

            inicio_buscas = perf_counter()
            for nome, seed in pares:
                ordem = list(range(len(configs)))
                rng.shuffle(ordem)
                for i in ordem:
                    rotulo = CONFIGS[i]
                    try:
                        busca = comp.buscar(instancias[nome], configs[i], funcoes[i], seed)
                    except Exception as erro:
                        linha = linha_busca(nome, rotulo, seed, status="erro_execucao",
                                           mensagem=f"{type(erro).__name__}: {erro}")
                    else:
                        linha = linha_busca(nome, rotulo, seed, busca=busca)
                    gravar(linha)
                    processadas += 1
                    decorrido = perf_counter() - inicio_buscas
                    restante = decorrido / processadas * (total - processadas)
                    texto = (f"{processadas / total:.1%} ({processadas}/{total}) | "
                             f"Decorrido {decorrido:.1f} s | Restante ~{restante:.1f} s | "
                             f"{nome} | {rotulo} | seed {seed}")
                    largura = max(largura, len(texto))
                    print("\r" + texto.ljust(largura), end="", flush=True)
    except KeyboardInterrupt:
        interrompido = True

    if largura:
        print()
    duracao = perf_counter() - inicio
    nomes = [p.stem for p in caminhos]
    buscas, erros, rejeitadas, processadas = ler_resultados(caminho_csv, nomes)
    cabecalho = "Experimento incompleto (interrompido por Ctrl+C)" if interrompido else "Experimento concluído"
    with redirect_stdout(StringIO()) as saida:
        print(f"{cabecalho}. {processadas}/{total} buscas executáveis processadas.")
        print("Configurações: " + ", ".join(f"{nome}.json" for nome in CONFIGS))
        print("Sementes: " + ", ".join(map(str, SEMENTES)))
        print(f"Orçamento por busca: {ORCAMENTO} avaliações. Duração total: {duracao:.3f} s.")
        apresentar_tabelas(nomes, buscas, erros, rejeicoes, erros_leitura, rejeitadas)
    resumo = saida.getvalue()
    (destino / "resumo.txt").write_text(resumo, encoding="utf-8")
    print(resumo, end="")
    print(f"\nResultados salvos em {destino}")
    return 130 if interrompido else 0


if __name__ == "__main__":
    raise SystemExit(main())
