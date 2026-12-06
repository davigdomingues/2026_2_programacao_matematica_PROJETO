# 2026_2_programacao_matematica_PROJETO

Este trabalho tem como objetivo aprofundar o conhecimento em otimização inteira, aplicando os conceitos teóricos na modelagem e na solução do Problema do Empacotamento (Bin Packing Problem - BPP) e suas variantes em contextos práticos e industriais.

## Solução exata

O arquivo `solucaoExata/codigos/main.py` implementa a formulação descrita em `documentos/relatorios/relatorioFinal/compilacaoOverleaf/relatorio.tex`. A instância considera operações com demanda e duração, classes de memory pools e regiões de SRAM. O modelo decide a classe, o início das operações, a quantidade de blocos, a região de cada pool e as regiões utilizadas.

A função objetivo minimiza a soma ponderada normalizada de capacidade reservada (`R`), memória ocupada (`M`) e fragmentação (`F`), com pesos `(0.6, 0.3, 0.1)`.

### Execução

As dependências são importadas somente quando o respectivo solver é solicitado:

Os comandos abaixo devem ser executados a partir da raiz do projeto, os quais servem para dar diferentes dimensões de instâncias para teste da aplicação:

```bash
python3 -m solucaoExata.codigos.main --solver both
python3 -m solucaoExata.codigos.main --solver gurobi --time-limit 60
python3 -m solucaoExata.codigos.main --solver scip --time-limit 60
python3 -m solucaoExata.codigos.main --solver both --output solucaoExata/resultados/minha_execucao.json
python3 -m solucaoExata.codigos.main --solver both --instance solucaoExata/dados/instancia_exemplo.json
python3 -m solucaoExata.codigos.main --solver both --all --time-limit 8
python3 -m solucaoExata.codigos.main --solver both --instance solucaoExata/dados/grande_porte_subotimo_tempo.json --time-limit 5
```

Alternativamente, estando dentro de `solucaoExata`, use:

```bash
python3 -m codigos.main --solver both
```

Também é possível executar o arquivo diretamente a partir da raiz do projeto:

```bash
python3 solucaoExata/codigos/main.py --solver both
```

O comando `python3 -m main` não é válido na raiz, pois não existe um módulo `main.py` nesse diretório.

### Configuração do ambiente

É recomendado usar um ambiente virtual para manter as dependências isoladas e evitar bloqueios de instalação global, como os impostos pelo PEP 668 em algumas distribuições Linux. Os comandos a seguir devem ser executados a partir da raiz do projeto.

#### Versões recomendadas

- Python 3.10 ou superior;
- Gurobi 13.x (ou 11.x+), com uma instalação de `gurobipy` compatível com a versão do Python;
- PySCIPOpt 6.x (ou 5.x+), com uma instalação do SCIP compatível com a versão do Python.

As versões de Gurobi e PySCIPOpt não são fixadas em um arquivo de dependências neste repositório. Portanto, deve-se confirmar a compatibilidade entre as versões instaladas e o interpretador escolhido. O SCIP pode ser utilizado sem licença comercial; o Gurobi requer uma licença válida, conforme descrito abaixo.

Em Linux e macOS:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install gurobipy pyscipopt
```

No Windows (PowerShell):

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install gurobipy pyscipopt
```

Com o ambiente ativado, execute o programa com o interpretador `python`:

```bash
python -m solucaoExata.codigos.main --solver both
```

Se o comando `python3` não estiver disponível no Linux ou macOS, use `python` no lugar dele. No VS Code, selecione o interpretador do ambiente virtual com `Python: Select Interpreter`: `./.venv/bin/python` em Linux/macOS ou `./.venv/Scripts/python.exe` no Windows.

O Gurobi também requer uma licença válida. Os resultados são gravados por padrão em `solucaoExata/resultados/resultados_simulacoes.json` e `solucaoExata/resultados/resultados_simulacoes.txt`; o caminho do JSON pode ser alterado com `--output`, e o TXT recebe automaticamente o mesmo nome-base. Ambos contêm a instância utilizada e uma entrada por solver, com status, objetivo, `R`, `M`, `F`, tempo, número de variáveis, número de restrições e gap. Se uma API não estiver instalada, o solver correspondente aparece com status `UNAVAILABLE` e a mensagem de erro.

O modelo usa soma ponderada, e não otimização lexicográfica estrita; essa terminologia deve permanecer consistente no relatório.

### Exemplo de saída

Para a instância `solucaoExata/dados/instancia_exemplo.json`, a execução:

```bash
python3 -m solucaoExata.codigos.main --solver both
```

gera arquivos em `solucaoExata/resultados/`. Um resumo representativo da saída é:

```text
GUROBI
------
status: OPTIMAL
variables: 471
constraints: 667
objective: 0.7349462365591397
R: 288.0
M: 112.0
F: 68.0

SCIP
----
status: optimal
variables: 471
constraints: 667
objective: 0.7349462365591397
R: 288.0
M: 112.0
F: 68.0
```

Os tempos de execução dependem do computador, das versões dos solvers e da licença utilizada, por isso não são reproduzidos no exemplo. A execução completa também inclui o `gap` e os tempos no JSON e no TXT.

## Documentação acadêmica

- [documentos/Enunciado.pdf](documentos/Enunciado.pdf): enunciado do projeto;
- [documentos/relatorios/relatorioFinal/compilacaoOverleaf/relatorio.tex](documentos/relatorios/relatorioFinal/compilacaoOverleaf/relatorio.tex): fonte LaTeX do relatório técnico da modelagem e da resolução;
- [documentos/relatorios/relatorioFinal/relatorioProjetoProgMat.pdf](documentos/relatorios/relatorioFinal/relatorioProjetoProgMat.pdf): versão compilada em PDF do relatório técnico final;
- [documentos/relatorios/relatorioRascunhosPreliminares/](documentos/relatorios/relatorioRascunhosPreliminares/): versões preliminares e materiais de apoio do relatório;
- [documentos/apresentacoes/](documentos/apresentacoes/): apresentações do projeto (Entregas 1 e 2).

### Organização do código

Os componentes da solução exata estão separados por responsabilidade:

- `solucaoExata/codigos/main.py`: argumentos de execução e coordenação dos solvers;
- `solucaoExata/codigos/data_loader.py`: leitura e validação das instâncias JSON;
- `solucaoExata/codigos/model.py`: instância, validação, parâmetros derivados e função objetivo;
- `solucaoExata/dados/`: arquivos JSON com os dados de cada cenário;
- `solucaoExata/codigos/gurobi_solver.py`: construção e execução do modelo no Gurobi;
- `solucaoExata/codigos/scip_solver.py`: construção e execução do modelo no SCIP;
- `solucaoExata/codigos/output.py`: gravação dos resultados em JSON e TXT;
- `solucaoExata/resultados/`: arquivos gerados pelas simulações.

## Documentação técnica da implementação

### Fluxo da execução

1. `main.py` interpreta `--solver`, `--instance`, `--time-limit` e `--output`.
2. `data_loader.py` lê o arquivo JSON selecionado e cria uma `Instance` validada.
3. `Instance.validate()` verifica dimensões, domínios, horizonte, pesos e compatibilidade.
4. `model_parameters()` calcula os parâmetros derivados da formulação.
5. `gurobi_solver.solve()` e/ou `scip_solver.solve()` constroem o mesmo modelo usando APIs diferentes.
6. Cada backend resolve o modelo e retorna um dicionário padronizado de métricas.
7. `output.py` grava os resultados em JSON e TXT.

### Estrutura da instância

`Instance` é uma dataclass imutável. Seus campos correspondem aos dados do relatório:

| Campo | Correspondência | Descrição |
| --- | --- | --- |
| `horizon` | $H$ | Número de períodos disponíveis. |
| `demand[k]` | $Q_k$ | Número de execuções do tipo $k$. |
| `duration[k]` | $L_k$ | Duração de cada execução do tipo $k$. |
| `memory[k]` | $s_k$ | Memória exigida por uma execução. |
| `block_size[j]` | $c_j$ | Tamanho do bloco do pool $j$. |
| `region_capacity[b]` | $C_b$ | Capacidade da região $b$. |
| `category[j]` | $g(j)$ | Categoria do pool $j$. |
| `weights` | $(\lambda_R,\lambda_M,\lambda_F)$ | Pesos da soma ponderada. |
| `max_pools` | $P_{\max}$ | Limite opcional de pools instalados. |

Os índices são baseados em zero. As propriedades `operations`, `pools` e `regions` fornecem os conjuntos de índices usados pelos modelos.

### Variáveis implementadas

Os dois backends criam as mesmas variáveis matemáticas:

- `x[k,j]`: classe de pool escolhida pelo tipo de operação;
- `starts[k,j,t]`: quantidade de execuções iniciadas no período $t$;
- `blocks[j]`: quantidade total de blocos do pool;
- `installed[j,b]`: indica a região onde o pool foi instalado;
- `blocks_region[j,b]`: blocos do pool reservados em uma região;
- `used_region[b]`: indica se a região de SRAM foi ativada.

Todas as variáveis de alocação são binárias e as variáveis de quantidade são inteiras não negativas.

### Restrições implementadas

As restrições são adicionadas nos dois solvers na mesma ordem lógica:

1. Cada operação escolhe exatamente uma classe compatível.
2. A demanda de cada operação é distribuída entre os instantes admissíveis.
3. A ocupação simultânea em cada período não pode exceder o número de blocos do pool.
4. Cada pool é instalado em no máximo uma região.
5. A quantidade total do pool é igual à soma das quantidades instaladas nas regiões.
6. Um pool instalado possui pelo menos um bloco e respeita $U_{jb}=\lfloor C_b/c_j\rfloor$.
7. Uma classe só pode ser usada se seu pool estiver instalado.
8. A soma dos blocos em cada região respeita a capacidade de SRAM.
9. Pools de categorias diferentes não compartilham a mesma região.
10. `max_pools`, quando definido, limita o número de pools instalados.

### Função objetivo e métricas

O modelo calcula:

- $R$: capacidade total das regiões ativadas;
- $M$: memória efetivamente ocupada pelos pools;
- $F$: fragmentação interna causada pelo tamanho dos blocos.

A função minimizada é a soma ponderada normalizada:

$$
\lambda_R\frac{R}{\overline R}+
\lambda_M\frac{M}{\overline M}+
\lambda_F\frac{F}{\overline F}.
$$

Cada resultado contém `status`, `runtime`, `variables`, `constraints`, `gap`, `objective`, `R`, `M` e `F`. Os quatro últimos valores dependentes de solução só aparecem quando o solver encontra uma solução.

### Formatos de saída

O JSON preserva a instância completa e uma lista de resultados, sendo adequado para leitura por scripts. O TXT apresenta os mesmos dados em seções legíveis. Se um solver não estiver instalado, sua entrada contém `status: UNAVAILABLE` e a mensagem de instalação, sem impedir a execução do outro backend.

### Alteração da instância e bateria de cenários (`solucaoExata/dados/`)

Para testar outro cenário, copie `solucaoExata/dados/instancia_exemplo.json`, altere os valores e informe o novo arquivo com `--instance` (ou utilize `--all` para processar todos os arquivos de `solucaoExata/dados/` e gravar `solucaoExata/resultados/resultado_<instancia>.json` e `.txt`). Não é necessário modificar os módulos dos solvers, dado que eles consomem a mesma interface e continuam gerando a mesma estrutura de resultados e conclusões automáticas.

O diretório `solucaoExata/dados/` inclui cenários representativos de viabilidade, grandes execuções e inviabilidade:

- **Otimalidade e casos viáveis (`pequeno/médio porte`)**:
  - `instancia_exemplo.json`: cenário base de referência (`OPTIMAL` em ambos, $R=288$, $M=112$, $F=68$);
  - `viavel_reuso_temporal.json`: alta reutilização temporal ($4{,}29\times$), fragmentação interna nula ($F=0$) e desativação de região excedente ($R=128$ de $192\text{ B}$);
  - `viavel_tradeoff_ponderado.json`: consolidação de operações heterogêneas sob `max_pools=3`, priorizando menor reserva $R$ em troca de fragmentação $F$;
  - `viavel_fronteira_capacidade.json`: operação na fronteira estrita de viabilidade com saturação total da SRAM ($R=M=288\text{ B}$, $100\%$ de ocupação e $F=0$).
- **Grandes execuções (`grande porte`)**:
  - `grande_porte_denso.json` ($1691$ variáveis, $1155$ restrições): horizonte longo ($H=16$) com $59$ execuções e alta eficiência de ocupação ($98{,}3\%$ da SRAM ativada, speedup de $5{,}37\times$ a favor do Gurobi);
  - `grande_porte_otimo.json` ($1891$ variáveis, $1568$ restrições): ambos provam otimalidade global ($R=584$, $M=520$, $F=425$), com o Gurobi mais de $11\times$ mais rápido que o SCIP;
  - `grande_porte_subotimo_tempo.json` ($1904$ variáveis, $1751$ restrições, `--time-limit 5`): Gurobi prova o ótimo ($R=524$, $M=468$, $F=238$, `gap=0.0`), enquanto o SCIP atinge `timelimit` com solução factível subótima ($R=540$, $M=464$, $F=226$, `gap=9.39%`);
  - `grande_porte_acima_licenca.json` ($2172$ variáveis, $828$ restrições): instância que excede o limite de $2000$ variáveis da licença restrita padrão do `gurobipy` (`LICENSE_LIMIT`), sendo resolvida até a otimalidade pelo solver livre SCIP.
- **Situações inviáveis (`solver` e `validação estrutural`)**:
  - `inviavel_capacidade_sram.json`: inviabilidade provada pelos solvers (`INFEASIBLE` / `infeasible`) por capacidade global de SRAM insuficiente frente ao pico simultâneo no horizonte;
  - `inviavel_segregacao_categorias.json`: inviabilidade provada pelos solvers por conflito entre $3$ categorias ativas de criticidade e apenas $2$ regiões físicas de SRAM;
  - `inviavel_limite_pools.json`: inviabilidade provada pelos solvers pela restrição `max_pools=2` frente a $3$ categorias ativas;
  - `inviavel_indivisibilidade_pool.json`: inviabilidade provada pelos solvers pela indivisibilidade espacial de um pool entre regiões ($\sum_b z_{jb}\le 1$) combinada ao pico temporal de uma operação;
  - `inviavel_bloco_maior_que_regiao.json`: inviabilidade provada pelos solvers quando o menor bloco compatível com uma operação excede a capacidade individual das regiões de SRAM ($U_{jb}=0$);
  - `inviavel_duracao_horizonte.json`: inviabilidade estrutural barrada na validação prévia (`Instance.validate()`) por duração $L_k > H$;
  - `inviavel_sem_pool_compativel.json`: inviabilidade estrutural barrada na validação prévia por ausência de pool candidato compatível em tamanho e categoria ($a_{kj}=0$).

## Solução alternativa

O arquivo `solucaoAlternativa/codigos/main.py` implementa uma meta-heurística baseada em Algoritmo Genético (AG) para resolver o mesmo problema de alocação temporal e espacial de *memory pools* em regiões de SRAM. A implementação utiliza exclusivamente a biblioteca padrão do Python 3.9+ (sem dependência de solvers externos ou licenças comerciais) e mantém implementações autônomas de `data_loader.py` e `model.py` alinhadas à solução exata para leitura das instâncias, validação estrutural prévia (incluindo demanda estritamente positiva e validação de `time_limit`) e cálculo das constantes de normalização $(\overline{R}, \overline{M}, \overline{F})$, avaliando os indivíduos pela mesma função objetivo ponderada acrescida de penalização para soluções inviáveis.

### Execução (Solução alternativa)

Os comandos abaixo devem ser executados a partir da raiz do projeto e consomem os mesmos arquivos de cenário disponíveis em `solucaoExata/dados/`, replicados em `solucaoAlternativa/dados/`:

```bash
python3 -m solucaoAlternativa.codigos.main
python3 -m solucaoAlternativa.codigos.main --instance solucaoAlternativa/dados/instancia_exemplo.json --seed 42
python3 -m solucaoAlternativa.codigos.main --config solucaoAlternativa/configuracoes/baseline.json --max-evaluations 3000
python3 -m solucaoAlternativa.codigos.main --instance solucaoAlternativa/dados/grande_porte_subotimo_tempo.json --time-limit 5
python3 -m solucaoAlternativa.codigos.main --all --time-limit 8
python3 -m solucaoAlternativa.codigos.main --output solucaoAlternativa/resultados/minha_execucao_ag.json
python3 -m solucaoAlternativa.codigos.main --verbose
python3 -m solucaoAlternativa.codigos.main --generations 5000 --tol 1e-6 --max-sem-melhora 150 --inspect
```

Opções de linha de comando disponíveis em `main.py`:

- `--instance`: arquivo JSON com os dados da instância (padrão `solucaoAlternativa/dados/instancia_exemplo.json`);
- `--config`: arquivo JSON com o perfil de configuração do AG em `solucaoAlternativa/configuracoes/` (padrão `baseline.json`);
- `--seed`: semente pseudoaleatória para reprodutibilidade (padrão `42`);
- `--time-limit`: limite máximo opcional de execução em segundos (padrão `None`, sem limite);
- `--max-evaluations`: limite opcional de avaliações efetivas (quando informado sem `--time-limit` e sem `--max-sem-melhora`, desativa a parada por estagnação para cumprir o orçamento integral);
- `--generations`: número máximo de gerações (padrão `10000`);
- `--tol`: tolerância mínima de melhora para reiniciar o contador de estagnação (padrão `1e-6`);
- `--max-sem-melhora`: limite de gerações consecutivas sem melhora relevante (padrão `150`);
- `--all`: executa todas as instâncias JSON em `solucaoAlternativa/dados/` gravando `resultado_ag_<instancia>.json` e `.txt`;
- `--output`: arquivo JSON de saída (ou diretório de destino quando combinado com `--all`);
- `--verbose` / `--inspect`: exibe no terminal o resumo detalhado da execução, o mapa espacial da SRAM e o cronograma temporal por pool (por padrão, o terminal exibe apenas a confirmação com os caminhos dos arquivos salvos).

Para executar os scripts comparativos sob orçamento fixo de avaliações efetivas e validação externa independente de certificados:

```bash
python3 -m solucaoAlternativa.codigos.comparar_ag
python3 -m solucaoAlternativa.codigos.testar_configuracoes
```

Alternativamente, estando dentro de `solucaoAlternativa`, utilize:

```bash
python3 -m codigos.main --instance /dados/instancia_exemplo.json
python3 -m codigos.main --instance dados/instancia_exemplo.json
python3 -m codigos.comparar_ag
python3 -m codigos.testar_configuracoes
```

Também é possível executar os arquivos diretamente a partir da raiz do projeto:

```bash
python3 solucaoAlternativa/codigos/main.py --instance solucaoAlternativa/dados/instancia_exemplo.json
python3 solucaoAlternativa/codigos/comparar_ag.py
python3 solucaoAlternativa/codigos/testar_configuracoes.py
```

### Exemplo de saída (Solução alternativa)

Para a instância `solucaoAlternativa/dados/instancia_exemplo.json`, a execução:

```bash
python3 -m solucaoAlternativa.codigos.main --instance solucaoAlternativa/dados/instancia_exemplo.json --seed 42
```

grava os arquivos de saída em `solucaoAlternativa/resultados/` (por padrão, `resultados_ag.json` e `resultados_ag.txt`, ou `resultado_ag_<instancia>.json` e `.txt` no modo `--all`). Um trecho representativo do arquivo TXT gerado é:

```text
ALGORITMO GENÉTICO
------------------
configuracao_nome: A-S10
status: FEASIBLE
motivo_encerramento: estagnacao
runtime: 0.0969159160158597
tempo_convergencia: 0.0006096659926697612
geracao_convergencia: 0
seed: 42
pop_size: 100
tol_melhora: 1e-06
max_sem_melhora: 150
crossover_rate: 0.7
mutation_rate: 0.5
elite_perc: 0.01
worst_perc: 0.1
generations: 150
crossovers: 4734
mutations: 6628
avaliacoes_efetivas: 11446
objective: 0.7349462365591398
R: 288.0
M: 112.0
F: 68.0

MAPA ESPACIAL (REGIOES DE SRAM)
-------------------------------
Regiao 0 (ATIVA [Categoria: comunicacao]): 16/128 bytes
  -> Pool 1: 1 blocos x 16B = 16B (offset 0..15)
Regiao 1 (ATIVA [Categoria: nao_critica]): 64/96 bytes
  -> Pool 11: 1 blocos x 64B = 64B (offset 0..63)
Regiao 2 (ATIVA [Categoria: critica]): 32/64 bytes
  -> Pool 6: 1 blocos x 32B = 32B (offset 0..31)

CRONOGRAMA TEMPORAL POR POOL
----------------------------
Pool 1 (bloco=16B, pico=1 blocos) | Ops associadas: [0, 2]
  Ocupacao por periodo [0..7]: [1, 1, 1, 1, 1, 1, 1, 1]
    Op 0 (s=12B): t in [0, 1]
    Op 2 (s=7B): t in [2, 2]
    Op 2 (s=7B): t in [3, 3]
    Op 0 (s=12B): t in [4, 5]
    Op 0 (s=12B): t in [6, 7]
Pool 6 (bloco=32B, pico=1 blocos) | Ops associadas: [1]
  Ocupacao por periodo [0..7]: [1, 1, 1, 1, 1, 1, 0, 0]
    Op 1 (s=25B): t in [0, 2]
    Op 1 (s=25B): t in [3, 5]
Pool 11 (bloco=64B, pico=1 blocos) | Ops associadas: [3]
  Ocupacao por periodo [0..7]: [1, 1, 0, 0, 0, 0, 0, 0]
    Op 3 (s=40B): t in [0, 1]

CONCLUSOES
==========
Solucao factivel encontrada pelo Algoritmo Genetico.
Valor da funcao objetivo: 0.734946.
Desempenho evolutivo: convergiu na geracao 0/150 em 0.000610 s (tempo total: 0.096916 s).
Encerramento: parada antecipada na geracao 150 (150 geracoes sem melhora > 1e-06).
Analise de capacidade (R e M): reservou R=288.0 B de 288 B disponiveis (100.0% da SRAM total) e ocupou M=112.0 B em pools (38.9% da capacidade ativada).
Analise de fragmentacao (F): F=68.0 B acumulados em 8 execucoes (media de 8.50 B por execucao).
Eficiencia de reutilizacao temporal: 140 B de demanda bruta acumulada atendidos com M=112.0 B de pools fisicos (fator de reuso temporal de 1.25x no horizonte H=8).
```

Os arquivos gerados registram hiperparâmetros da execução (`configuracao_nome`, `seed`, `pop_size`, `tol_melhora`, `max_sem_melhora`, `crossover_rate`, `mutation_rate`, `elite_perc` e `worst_perc`), contadores da busca evolutiva (`generations`, `crossovers`, `mutations` e `avaliacoes_efetivas`) e métricas de resultado (`status`, `motivo_encerramento`, `runtime`, `tempo_convergencia`, `geracao_convergencia`, `objective`, `R`, `M` e `F`), além do mapa espacial e do cronograma temporal por pool. Quando existe um resultado exato compatível em `solucaoExata/resultados/resultado_<instancia>.json` (com os mesmos dados da instância), `main.py` calcula e registra automaticamente `exact_reference` e `gap` nos arquivos de saída e nas conclusões. Para facilitar a leitura direta, o arquivo TXT filtra redundâncias e campos opcionais `None`, incluindo a seção `CONCLUSOES` com análise de capacidade, fragmentação, reuso temporal e diagnóstico de inviabilidade (ou `INVALID_INSTANCE` na validação prévia). Já o arquivo JSON preserva a estrutura completa para processamento posterior, incluindo `configuracao`, `cromossomos`, `mapa_espacial`, `cronograma_temporal` e `historico_fitness`. Em instâncias inviáveis (`status: INFEASIBLE`), `objective` permanece `null` no JSON (e omitido no TXT), registrando apenas o melhor `fitness` penalizado junto do diagnóstico estrutural. Os valores de `runtime` e `tempo_convergencia` variam conforme a configuração da rodada e o hardware utilizado.

### Organização do código (Solução alternativa)

A arquitetura espelha a modularização da solução exata, separando interface de linha de comando, configuração, representação, decodificação, operadores genéticos, motor evolutivo, persistência e experimentos comparativos:

- `solucaoAlternativa/codigos/main.py`: leitura dos argumentos de execução (`--instance`, `--config`, `--time-limit`, `--max-evaluations`, `--generations`, `--tol`, `--max-sem-melhora`, `--seed`, `--all`, `--output`, `--verbose`/`--inspect`), resolução de caminhos relativos/atalhos, busca opcional de referência exata e coordenação das execuções;
- `solucaoAlternativa/codigos/configuracao.py`: carregamento, validação e resolução dos arquivos JSON de configuração, além da configuração padrão `configuracao_padrao()`;
- `solucaoAlternativa/configuracoes/`: oito perfis JSON usados nos estudos de sensibilidade e ablação (`baseline.json`, `mutacao_baixa.json`, `mutacao_alta.json`, `cruzamento_reduzido.json`, `sem_elitismo.json`, `sem_piores.json`, `explotativo.json` e `exploratorio.json`);
- `solucaoAlternativa/codigos/representation.py`: definição de `Individuo`, contexto pré-computado `EvalContext` (`build_eval_context`), inicialização híbrida (`criar_populacao`) com opção puramente aleatória (`criar_populacao_aleatoria`) e verificação de invariantes (`validar_populacao`);
- `solucaoAlternativa/codigos/decoder.py`: escalonamento temporal com poda antecipada e cache limitado por sequência de pool (`_schedule_pool_peak`, `decodificar_temporal`), empacotamento espacial *Best-Fit* segregado em três níveis (`best_fit`) e opção legada *First-Fit* (`first_fit`), avaliação rápida incremental (`avaliar_individuo`), penalidade composta (`calcular_fitness`) e legada (`calcular_fitness_pools_exigidos`), auditoria contra `objective_expressions` (`decodificar_solucao`) e inspeção estruturada (`construir_inspecao_solucao`, `inspecionar_solucao`);
- `solucaoAlternativa/codigos/operators.py`: seleção por torneio (`selecao_torneio`), *Order Crossover* modular (`order_crossover_unico`) e adaptado para multisets em $O(|K|)$ (`order_crossover_multiset`), cruzamento particionado por categoria (`cruzar_individuos`) e uniforme (`cruzar_individuos_uniforme`), mutação consolidada intra-categoria (`mutar_individuo`) e simples (`mutar_individuo_simples`), e substituição geracional sem clonagem redundante (`substituir_populacao`);
- `solucaoAlternativa/codigos/funcoes_ag.py`: fachada de compatibilidade que reexporta as estruturas, decodificadores e operadores definidos em `representation.py`, `decoder.py` e `operators.py`;
- `solucaoAlternativa/codigos/geneticAlg.py`: orquestração do ciclo geracional (`run_genetic`), validação dos parâmetros de parada, rastreamento de convergência e auditoria final de paridade numérica;
- `solucaoAlternativa/codigos/output.py`: persistência estruturada em JSON e TXT com mapa espacial, cronograma temporal, diagnóstico de inviabilidade, conclusões e histórico de aptidão (`historico_fitness`);
- `solucaoAlternativa/codigos/comparar_ag.py` e `solucaoAlternativa/codigos/testar_configuracoes.py`: baterias experimentais comparativas sob orçamento fixo de avaliações efetivas (`ORCAMENTO = 3000`, 30 sementes) e validador independente de certificados (`validar_certificado`);
- `solucaoAlternativa/codigos/data_loader.py` e `solucaoAlternativa/codigos/model.py`: leitura do JSON, validação estrutural (`Instance.validate()` com demanda estritamente positiva e `validate_time_limit`), cálculo dos parâmetros derivados (`model_parameters`) e função objetivo (`objective_expressions`);
- `solucaoAlternativa/resultados/`: diretório padrão onde são salvos os relatórios gerados pelo AG e os diretórios de saída dos experimentos em lote.

### Documentação técnica do Algoritmo Genético

#### Fluxo da execução (AG)

1. `main.py` interpreta os parâmetros de execução e carrega a configuração via `configuracao.py`.
2. `data_loader.py` lê o arquivo JSON selecionado e constrói a instância `Instance`.
3. `Instance.validate()` aplica as verificações estruturais prévias (dimensões, horizonte, demandas positivas, pesos e compatibilidade), barrando entradas estruturalmente inválidas com `INVALID_INSTANCE`.
4. `model_parameters()` calcula os parâmetros derivados e os fatores de normalização $(\overline{R}, \overline{M}, \overline{F})$, enquanto `build_eval_context()` pré-computa tabelas indexadas por inteiros (`EvalContext`) reutilizadas em todas as gerações.
5. `representation.py` gera a população inicial (híbrida por padrão, ou aleatória conforme o perfil JSON) e valida todas as invariantes estruturais.
6. A cada geração, `decoder.py` avalia novos indivíduos de forma incremental com cache temporal por pool e empacotamento *Best-Fit* segregado, e `geneticAlg.py` com `operators.py` executam seleção por torneio, cruzamento, mutação e substituição geracional até atingir um critério de parada, registrando `avaliacoes_efetivas`, `tempo_convergencia` e `geracao_convergencia`.
7. Ao final da busca, soluções factíveis têm $(R, M, F)$ e objetivo auditados contra `model.objective_expressions`, `construir_inspecao_solucao()` extrai o mapa espacial e o cronograma temporal, e `output.py` grava os relatórios em JSON e TXT (com `exact_reference` e `gap` quando houver resultado exato compatível).

#### Representação cromossômica e decodificação

Cada indivíduo é codificado indiretamente por três cromossomos complementares:

- `pool_chromo`: vetor $\mathbf{p} = (p_1, \ldots, p_{|K|})$ em que cada gene $p_k$ seleciona um pool candidato compatível em tamanho, $c_{p_k} \geq s_k$, e categoria, $g(p_k) = g_{\mathrm{op}}(k)$, para o tipo de operação $k$;
- `ops_order_chromo`: permutação com repetição de comprimento $\sum_{k \in K} Q_k$, contendo $Q_k$ ocorrências de cada tipo $k$ e definindo a ordem de inserção das execuções no horizonte;
- `pool_order_chromo`: permutação dos índices de pools candidatos, definindo a ordem de prioridade para empacotamento nas regiões de SRAM.

A decodificação em uma solução completa ocorre em duas etapas determinísticas:

1. **Escalonamento temporal:** particionando `ops_order_chromo` por pool atribuído (uma vez que pools distintos são temporalmente independentes), cada execução é alocada no instante admissível $t \in \{0, \ldots, H - L_k\}$ que minimiza o aumento do pico de uso simultâneo no pool selecionado (desempatando pelo instante mais cedo). Na avaliação rápida, a busca de janelas aplica poda antecipada (encerrando a varredura ao encontrar ocupação nula ou ao atingir o melhor pico conhecido) associada a um cache limitado (`32768` entradas) indexado pela sequência de operações de cada pool. A quantidade de blocos $n_j$ de cada pool resulta diretamente do pico máximo de ocupação ao longo do horizonte $P = \{0, \ldots, H-1\}$.
2. **Empacotamento espacial (*Best-Fit* segregado):** os pools ativos, com $n_j > 0$, são processados na ordem definida por `pool_order_chromo` e instalados integralmente segundo três níveis estritos de prioridade: (i) reaproveitar a região ativa da mesma categoria $g(j)$ com menor capacidade residual suficiente ($C_b^{\mathrm{res}} \geq c_j n_j$); (ii) abrir a menor região vazia capaz de consolidar toda a carga restante da categoria; ou (iii) abrir a menor região vazia suficiente para $c_j n_j$. Para estudos comparativos, a regra *First-Fit* segregada também permanece disponível via configuração (`"espacial": "first_fit"`).

#### Operadores genéticos, otimizações estruturais e controle de diversidade

- **População inicial híbrida (`hibrida`, padrão):** gerada sob semente fixa para reprodutibilidade experimental, combinando 80% de indivíduos aleatórios compatíveis (diversidade) com 20% inicializados de forma guiada (metade escolhendo o menor bloco compatível para reduzir $F$ e metade aplicando consolidação por categoria para auxiliar cenários com `max_pools` restrito). A inicialização puramente aleatória (`aleatoria`) permanece selecionável via JSON.
- **Seleção:** seleção por torneio ($k = 3$ por padrão, configurável em `selecao.k`) entre subconjuntos aleatórios da população, priorizando indivíduos de menor aptidão.
- **Cruzamento (*crossover*):** no modo padrão (`categoria_ox`), `pool_chromo` alterna com igual probabilidade (50%/50%) entre *cruzamento por bloco de categoria* (preservando consolidações intra-categoria) e *cruzamento uniforme* gene a gene; `pool_order_chromo` aplica *Order Crossover* (`OX1`) com percurso circular modular; e `ops_order_chromo` aplica `OX1` adaptado para multisets com contagem de cotas em $O(|K|)$ via vetor de demandas. A variante puramente uniforme em `pool_chromo` (`uniforme_ox`) também é configurável.
- **Mutação:** no modo padrão (`consolidada`), `pool_chromo` reatribui pools compatíveis com viés de 60% para consolidação em pools já ativos no indivíduo; `ops_order_chromo` aplica troca (*swap*) ou inversão estritamente intra-categoria (evitando movimentos neutros entre categorias distintas que não compartilham pools); e `pool_order_chromo` aplica troca ou inversão de subsegmento. A variante simples sem viés/particionamento (`simples`) permanece configurável.
- **Elitismo e manutenção de diversidade:** uma parcela fixa dos melhores indivíduos (`taxa_elitismo`) é transferida diretamente para a geração seguinte para manter boas combinações genéticas ativas no conjunto reprodutivo, enquanto a melhor solução global e a melhor factível são acompanhadas separadamente. Em complemento, uma fração reduzida dos piores indivíduos (`taxa_piores`) também é preservada para manter variabilidade genética e mitigar a convergência prematura em ótimos locais. A substituição geracional opera sem clonagem redundante dos sobreviventes (já que indivíduos armazenados na população nunca sofrem mutação *in-place*) e respeita explicitamente `0.0` em cada taxa para estudos de ablação.
- **Otimizações de desempenho:** o contexto pré-computado `EvalContext` concentra vetores indexados por inteiros (`durations`, `max_starts`, `max_blocks_mat`, `frag_table`, pesos normalizados e `zeros_h`), eliminando acessos repetidos a propriedades e dicionários no laço evolutivo; a avaliação rápida calcula $R$, $M$ e $F$ de forma incremental (com $F$ em $O(|K|)$ via `frag_table`), delegando a reconstrução completa do cronograma e a auditoria contra `objective_expressions` para o encerramento da execução.
- **Critérios de parada:** atingimento do limite máximo de tempo (`--time-limit`), do limite de avaliações efetivas (`--max-evaluations`), conclusão do número máximo de gerações (`--generations`) ou estagnação da melhor aptidão por um número consecutivo de gerações (`--max-sem-melhora`, padrão `150`) sem melhoria superior a `--tol` (reiniciando também na primeira transição para a região factível).

#### Função de aptidão e tratamento de inviabilidade

O atendimento integral das demandas, o respeito ao horizonte $H$, a compatibilidade operação-pool, a indivisibilidade espacial dos pools e a segregação entre categorias distintas são garantidos por construção pelo decodificador *Best-Fit* segregado (bem como pela opção configurável *First-Fit*).

No modo padrão (`deficit_composto`), quando algum pool ativo não cabe em nenhuma região compatível (gerando déficit acumulado de memória $\Delta_{\text{mem}} > 0$) ou quando o número de pools ativos ($n_j > 0$) ultrapassa `max_pools` ($\Delta_{\text{pools}} > 0$), o indivíduo permanece na população com penalidade composta:

$$
\text{Fitness}(\mathbf{p}, \boldsymbol{\pi}_{\text{op}}, \boldsymbol{\pi}_{\text{pool}}) =
\lambda_R\frac{R}{\overline R} +
\lambda_M\frac{M}{\overline M} +
\lambda_F\frac{F}{\overline F} +
\Phi,
\qquad
\Phi = \Phi_{\text{base}} + w_{\text{mem}}\frac{\Delta_{\text{mem}}}{\overline M} + w_{\text{pool}}\Delta_{\text{pools}},
$$

com $\Phi = 0$ para soluções factíveis e constantes adotadas $\Phi_{\text{base}} = 2{,}0$, $w_{\text{mem}} = 10{,}0$ e $w_{\text{pool}} = 2{,}0$. Como $\Phi_{\text{base}} > 1{,}0$ e o custo normalizado de qualquer solução válida pertence a $[0, 1]$, toda solução factível possui aptidão estritamente melhor que qualquer solução inviável, enquanto os pesos $w_{\text{mem}}$ e $w_{\text{pool}}$ orientam a evolução em direção à região factível. Para fins comparativos, o esquema legado baseado em pools exigidos (`pools_exigidos`) também permanece selecionável via arquivo de configuração.
