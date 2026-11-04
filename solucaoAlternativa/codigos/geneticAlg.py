"""Backend do Algoritmo Genético para a formulacao de memory pools."""

from __future__ import annotations

import importlib
from typing import Any

from .model import Instance model_parameters, objective_expressions

def run_genetic(instance: Instance, time_limit: float | None = None) -> dict[str, Any]:
	## Definir taxas de cross_over, mutação
	## Definir tamanho da população
	## Definir tolerância de melhora da função objetivo
	## Deninir número máximo de gerações permitido sem melhora da função objetivo
	## (Melhor serem parâmetros de run_genetic)

	## Definir a ordem de uso das regiões de SRAM (decrescente em área ou ordem original), gerando as matrizes Memória X tempo

	## Gerar a população inicial de soluções 
	## (Cromossomos com a ordem de inserções de pools usando a política de inserção Bottom-Left, retornando sempre ao primerio bin utilizável)

	## Laço de gerações com:
		## Seleção 
		## (Exige montagem da solução para cálculo do valor de fitness, que deve ser armazenado para evitar re-trabalho em cada solução da população)
		## Cross-over (Produz prole "misturando" ordens de inserção de pools)
		## Mutação (Troca a ordem de inserção de pools em um mesmo cromossomo)
		## Substituição (Tira indivíduos da população para o recebimento da nova prole)
		## Inversão (Tira indivíduos da população para permanência dos piores valores de fitness, para variabilidade)
		## (Sempre guardando a melhor solução até o momento)
		## (Sempre contando o número de cross-overs)
		## (Sempre contando o número de mutações)

	## Composição de {result}

	return result