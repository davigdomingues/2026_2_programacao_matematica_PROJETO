# 2026_2_programacao_matematica_PROJETO

Este trabalho tem como objetivo aprofundar o conhecimento em otimização inteira, aplicando os conceitos teóricos na modelagem e na solução do Problema do Empacotamento (Bin Packing Problem - BPP) e suas variantes em contextos práticos e industriais.

## Solução alternativa

[a ser inserido]

[a ser inserido]

## Solução exata

O arquivo `solucaoExata/codigos/main.py` implementa a formulação descrita em `relatorio.tex`. A instância considera operações com demanda e duração, classes de memory pools e regiões de SRAM. O modelo decide a classe, o início das operações, a quantidade de blocos, a região de cada pool e as regiões utilizadas.

A função objetivo minimiza a soma ponderada normalizada de capacidade reservada (`R`), memória ocupada (`M`) e fragmentação (`F`), com pesos `(0.6, 0.3, 0.1)`.

### Execução

As dependências são importadas somente quando o respectivo solver é solicitado:

Os comandos abaixo devem ser executados a partir da raiz do projeto (servem para dar diferentes dimensões de instâncias para teste da aplicação):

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
- Gurobi 11.x, com uma instalação de `gurobipy` compatível com a versão do Python;
- PySCIPOpt 5.x, com uma instalação do SCIP compatível com a versão do Python.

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

- [Enunciado.pdf](Enunciado.pdf): enunciado do projeto;
- [relatorio.tex](relatorio.tex): fonte LaTeX do relatório técnico da modelagem e da resolução;
- `relatorioRascunhos/`: versões preliminares e materiais de apoio do relatório.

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
