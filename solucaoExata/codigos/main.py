"""CLI da solucao exata para a variante de bin packing.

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
    from .gurobi_solver import solve as solve_gurobi
    from .model import Instance
    from .output import save_results, save_text_results
    from .scip_solver import solve as solve_scip

except ImportError:
    # Quando chamado como arquivo, a raiz do projeto entra no sys.path.
    project_root = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(project_root))
    from solucaoExata.codigos.data_loader import load_instance
    from solucaoExata.codigos.gurobi_solver import solve as solve_gurobi
    from solucaoExata.codigos.model import Instance
    from solucaoExata.codigos.output import save_results, save_text_results
    from solucaoExata.codigos.scip_solver import solve as solve_scip

# Alias usado para tratar Gurobi e SCIP com a mesma interface.
Solver = Callable[[Instance, Any], dict[str, Any]]
# Saida padrao fica fora de codigos, junto dos demais resultados do projeto.
DEFAULT_OUTPUT = (
    Path(__file__).resolve().parents[1] / "resultados" / "resultados_simulacoes.json"
)


def parse_arguments() -> argparse.Namespace:
    """Le o solver, a instancia, o limite de tempo e o caminho de saida."""
    parser = argparse.ArgumentParser(description=__doc__)
    # Permite executar um backend isolado ou comparar os dois.
    parser.add_argument("--solver", choices=("gurobi", "scip", "both"), default="both")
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


def selected_solvers(name: str) -> dict[str, Solver]:
    """Mapeia a opcao da CLI para as funcoes de solver correspondentes."""
    # O nome recebido pela CLI e associado a uma funcao concreta.
    solvers: dict[str, Solver] = {
        "gurobi": solve_gurobi,
        "scip": solve_scip,
    }
    # Retorna ambos ou apenas o backend solicitado.
    return solvers if name == "both" else {name: solvers[name]}


def run_solvers(
    instance: Instance,
    solvers: dict[str, Solver],
    time_limit: float | None,
) -> list[dict[str, Any]]:
    """Executa os backends e normaliza erros de disponibilidade.

    A indisponibilidade de uma biblioteca nao interrompe os outros solvers:
    ela e registrada como ``UNAVAILABLE`` no resultado persistido.
    """
    # Uma lista uniforme facilita salvar e comparar os backends.
    results = []
    for name, solver in solvers.items():
        try:
            # Cada backend recebe exatamente a mesma instancia e limite de tempo.
            result = solver(instance, time_limit)
        except RuntimeError as error:
            result = {
                "solver": name.upper(),
                "status": "UNAVAILABLE",
                "error": str(error),
            }
        # Mesmo resultados de erro sao preservados para auditoria da execucao.
        results.append(result)
    return results


def main() -> None:
    """Coordena uma execucao completa e grava os dois formatos de resultado."""
    # Le a configuracao escolhida pelo usuario.
    args = parse_arguments()
    # Os dados da instancia ficam fora do codigo e sao validados pelo carregador.
    instance = load_instance(args.instance)
    # Executa os backends selecionados e coleta suas metricas.
    results = run_solvers(
        instance,
        selected_solvers(args.solver),
        args.time_limit,
    )
    # Persiste a mesma lista em formato estruturado e em formato legivel.
    save_results(args.output, instance, results)
    text_output = args.output.rsplit(".", 1)[0] + ".txt"
    save_text_results(text_output, instance, results)
    print(f"Resultados salvos em: {args.output} e {text_output}")


if __name__ == "__main__":
    main()
