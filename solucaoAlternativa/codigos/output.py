## Deve produzir algo similar ao seguinte arranjo:

## Json
'''{
  "instance": {
    "horizon": 8,
    "demand": [
      3,
      2,
      2,
      1
    ],
    "duration": [
      2,
      3,
      1,
      2
    ],
    "memory": [
      12,
      25,
      7,
      40
    ],
    "operation_category": [
      "comunicacao",
      "critica",
      "comunicacao",
      "nao_critica"
    ],
    "block_size": [
      8,
      16,
      32,
      64,
      8,
      16,
      32,
      64,
      8,
      16,
      32,
      64
    ],
    "region_capacity": [
      128,
      96,
      64
    ],
    "category": [
      "comunicacao",
      "comunicacao",
      "comunicacao",
      "comunicacao",
      "critica",
      "critica",
      "critica",
      "critica",
      "nao_critica",
      "nao_critica",
      "nao_critica",
      "nao_critica"
    ],
    "weights": [
      0.6,
      0.3,
      0.1
    ],
    "max_pools": null
  },
  "results": [
    {
      "val_tol": 0.05,
      "ger_tol": 20,
      "taxa cross": 0.4,
      "taxa mutacao": 0.05,
      "status": "valida"
      "runtime": 0.17798221499833744,
      "crossovers": 471,
      "geracoes": 667,
      "mutacoes": 1561,
      "gap": 0.0,
      "objective": 0.7349462365591397,
      "R": 288.0,
      "M": 112.0,
      "F": 68.0
    }
  ]
}
'''

## txt
'''RESULTADOS DAS SIMULACOES
==========================

INSTANCIA
horizon: 8
demand: [3, 2, 2, 1]
duration: [2, 3, 1, 2]
memory: [12, 25, 7, 40]
operation_category: ['comunicacao', 'critica', 'comunicacao', 'nao_critica']
block_size: [8, 16, 32, 64, 8, 16, 32, 64, 8, 16, 32, 64]
region_capacity: [128, 96, 64]
category: ['comunicacao', 'comunicacao', 'comunicacao', 'comunicacao', 'critica', 'critica', 'critica', 'critica', 'nao_critica', 'nao_critica', 'nao_critica', 'nao_critica']
weights: [0.6, 0.3, 0.1]
max_pools: None

Algoritmo Genético
----
valor de tolerancia: 0,05
gerações de tolerancia: 20
taxa de cross-over: 0.4
taxa de mutação: 0.05
status: valida
runtime: 0.17798221499833744
gerações: 471
cross-overs: 667
mutações: 1561
gap: 0.0
objective: 0.7349462365591397
R: 288.0
M: 112.0
F: 68.0

CONCLUSOES
==========
Solucao válida encontrada.
Valor da funcao objetivo: 0.734946.'''

