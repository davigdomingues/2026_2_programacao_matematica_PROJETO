"""CLI da solucao exata para a variante de bin packing.

O modulo pode ser executado como pacote, com ``python -m`` a partir da raiz
do projeto, ou diretamente como arquivo. Em ambos os casos, ele seleciona os
backends, carrega a instancia JSON informada e grava JSON e TXT.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

try:
    # Quando chamado como modulo, os imports relativos preservam a estrutura do pacote.
    from .data_loader import load_instance
    from .gurobi_solver import solve as solve_gurobi
    from .model import Instance
    from .output import (
        save_invalid_instance_results,
        save_results,
        save_text_results,
    )
    from .scip_solver import solve as solve_scip

except ImportError:
    # Quando chamado como arquivo, a raiz do projeto entra no sys.path.
    project_root = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(project_root))
    from solucaoExata.codigos.data_loader import load_instance
    from solucaoExata.codigos.gurobi_solver import solve as solve_gurobi
    from solucaoExata.codigos.model import Instance
    from solucaoExata.codigos.output import (
        save_invalid_instance_results,
        save_results,
        save_text_results,
    )
    from solucaoExata.codigos.scip_solver import solve as solve_scip

# Alias usado para tratar Gurobi e SCIP com a mesma interface.
Solver = Callable[[Instance, Any], dict[str, Any]]
# Diretorios padrao de entrada e saida da solucao exata.
DATA_DIR = Path(__file__).resolve().parents[1] / "dados"
RESULTS_DIR = Path(__file__).resolve().parents[1] / "resultados"
# Saida padrao fica fora de codigos, junto dos demais resultados do projeto.
DEFAULT_OUTPUT = RESULTS_DIR / "resultados_simulacoes.json"


def parse_arguments() -> argparse.Namespace:
    """Le o solver, a instancia, o limite de tempo e o caminho de saida."""
    parser = argparse.ArgumentParser(description=__doc__)
    # Permite executar um backend isolado ou comparar os dois.
    parser.add_argument("--solver", choices=("gurobi", "scip", "both"), default="both")
    # None deixa cada solver trabalhar ate concluir; um valor limita segundos.
    parser.add_argument("--time-limit", type=float, default=None)
    parser.add_argument(
        "--instance",
        default=str(DATA_DIR / "instancia_exemplo.json"),
        help="Arquivo JSON com os dados da instancia.",
    )
    # O TXT e derivado automaticamente trocando a extensao deste caminho.
    parser.add_argument(
        "--output",
        default=None,
        help="Arquivo JSON de saida (ou diretorio de destino quando usado com --all).",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Executa todas as instancias JSON presentes em solucaoExata/dados.",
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


def execute_instance(
    instance_path: str | Path,
    output_path: str | Path,
    solver_name: str,
    time_limit: float | None,
) -> None:
    """Executa os solvers selecionados para uma instancia e persiste JSON e TXT."""
    solvers = selected_solvers(solver_name)
    json_output = str(output_path)
    text_output = json_output.rsplit(".", 1)[0] + ".txt"
    try:
        # Os dados da instancia ficam fora do codigo e sao validados pelo carregador.
        instance = load_instance(instance_path)
    except ValueError as error:
        raw_data = json.loads(Path(instance_path).read_text(encoding="utf-8"))
        save_invalid_instance_results(
            json_output,
            text_output,
            raw_data,
            str(error),
            list(solvers.keys()),
        )
        print(f"Resultados (validacao previa) salvos em: {json_output} e {text_output}")
        return

    # Executa os backends selecionados e coleta suas metricas.
    results = run_solvers(
        instance,
        solvers,
        time_limit,
    )
    # Persiste a mesma lista em formato estruturado e em formato legivel.
    save_results(json_output, instance, results)
    save_text_results(text_output, instance, results)
    print(f"Resultados salvos em: {json_output} e {text_output}")


def main() -> None:
    """Coordena uma execucao completa e grava os dois formatos de resultado."""
    # Le a configuracao escolhida pelo usuario.
    args = parse_arguments()
    if args.all:
        # Se --all estiver presente, --output deve ser um diretorio.
        # (Exceto quando --output for None, caso em que usamos o padrao).
        if args.output is not None:
            output_dir = Path(args.output)
            if output_dir.suffix.lower() in {".json", ".txt"} or (
                output_dir.exists() and output_dir.is_file()
            ):
                raise SystemExit(
                    "Erro: com --all, --output deve indicar um diretorio de destino, nao um arquivo."
                )
            output_dir.mkdir(
                parents=True, exist_ok=True
            )  # Cria o diretorio se nao existir
        # Caso o usuario nao especifique um diretorio de saida, usamos o padrao
        else:
            output_dir = RESULTS_DIR

        # Itera sobre todas as instancias JSON presentes no diretorio de dados
        for instance_file in sorted(DATA_DIR.glob("*.json")):
            target_output = output_dir / f"resultado_{instance_file.stem}.json"
            execute_instance(
                instance_file,
                target_output,
                args.solver,
                args.time_limit,
            )
            # Se a instancia exemplo foi processada e o usuario nao especificou diretorio de saida,
            # copia-se o resultado para o local padrao solucaoExata/resultados/.
            if instance_file.name == "instancia_exemplo.json" and args.output is None:
                default_json = str(DEFAULT_OUTPUT)
                default_txt = default_json.rsplit(".", 1)[0] + ".txt"
                target_txt = str(target_output).rsplit(".", 1)[0] + ".txt"
                DEFAULT_OUTPUT.write_text(
                    target_output.read_text(encoding="utf-8"),
                    encoding="utf-8",
                )
                # O mesmo acontece com o TXT.
                Path(default_txt).write_text(
                    Path(target_txt).read_text(encoding="utf-8"),
                    encoding="utf-8",
                )
        return

    # Se nao estiver usando --all, executa apenas a instancia fornecida.
    output_path = args.output if args.output is not None else str(DEFAULT_OUTPUT)
    execute_instance(args.instance, output_path, args.solver, args.time_limit)


if __name__ == "__main__":
    main()
