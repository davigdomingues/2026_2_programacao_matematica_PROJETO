"""CLI da solucao alternativa para a variante de bin packing.

O modulo pode ser executado como pacote, com ``python -m`` a partir da raiz
do projeto, ou diretamente como arquivo. Em ambos os casos, ele seleciona os
backends, carrega a instancia JSON informada e grava JSON e TXT.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

try:
    # Quando chamado como modulo, os imports relativos preservam a estrutura do pacote.
    from .data_loader import load_instance
    from .geneticAlg import run_genetic
    from .model import Instance
    #from .output import save_results, save_text_results

except ImportError:
    # Quando chamado como arquivo, a raiz do projeto entra no sys.path.
    project_root = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(project_root))
    from solucaoAlternativa.codigos.data_loader import load_instance
    from solucaoAlternativa.codigos.model import Instance
    #from solucaoAlternativa.codigos.output import save_results, save_text_results

# Saida padrao fica fora de codigos, junto dos demais resultados do projeto.
DEFAULT_OUTPUT = (
    Path(__file__).resolve().parents[1] / "resultados" / "resultados_simulacoes.json"
)

def parse_arguments() -> argparse.Namespace:
    """Le a instancia, o limite de tempo e o caminho de saida."""
    parser = argparse.ArgumentParser(description=__doc__)
    # None deixa cada solver trabalhar ate concluir; um valor limita segundos.
    parser.add_argument("--time-limit", type=float, default=None)
    parser.add_argument(
        "--instance",
        default=str(
            Path(__file__).resolve().parents[1] / "dados" / "instancia_exemplo.json"
        ),
        help="Arquivo JSON com os dados da instancia.",
    )
    # O TXT e derivado automaticamente trocando a extensao deste caminho.
    parser.add_argument(
        "--output",
        default=str(DEFAULT_OUTPUT),
        help="Arquivo JSON que recebera os resultados.",
    )
    return parser.parse_args()


def main() -> None:
    """Coordena uma execucao completa e grava os dois formatos de resultado."""
    # Le a configuracao escolhida pelo usuario.
    args = parse_arguments()
    # Os dados da instancia ficam fora do codigo e sao validados pelo carregador.
    instance = load_instance(args.instance)
    print(instance)
    # Executa o algoritmo genético, coletando seus resultados.
    '''results = run_genetic(
        instance,
        args.time_limit,
    )
    # Persiste a mesma lista em formato estruturado e em formato legivel.
    save_results(args.output, instance, results)
    text_output = args.output.rsplit(".", 1)[0] + ".txt"
    save_text_results(text_output, instance, results)
    print(f"Resultados salvos em: {args.output} e {text_output}")'''


if __name__ == "__main__":
    main()
