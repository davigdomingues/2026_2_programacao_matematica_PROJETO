"""Executa o AG para uma instância de alocação de pools em SRAM e grava JSON e TXT."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

try:
    # Quando chamado como modulo, os imports relativos preservam a estrutura do pacote.
    from .configuracao import carregar_configuracao
    from .data_loader import load_instance
    from .geneticAlg import run_genetic
    from .output import (
        build_ga_result_record,
        save_invalid_instance_results,
        save_results,
        save_text_results,
    )

except ImportError:
    # Quando chamado como arquivo, a raiz da solucao entra no sys.path.
    project_root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(project_root))
    from codigos.configuracao import carregar_configuracao
    from codigos.data_loader import load_instance
    from codigos.geneticAlg import run_genetic
    from codigos.output import (
        build_ga_result_record,
        save_invalid_instance_results,
        save_results,
        save_text_results,
    )


RAIZ_PROJETO = Path(__file__).resolve().parents[1]
DATA_DIR = RAIZ_PROJETO / "dados"
RESULTS_DIR = RAIZ_PROJETO / "resultados"
DEFAULT_OUTPUT = RESULTS_DIR / "resultados_ag.json"
DEFAULT_TOL_MELHORA = 1e-6


def parse_arguments() -> argparse.Namespace:
    """Lê a instância, a configuração e os controles de execução."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--time-limit", type=float, default=None)
    parser.add_argument(
        "--instance",
        default=DATA_DIR / "instancia_exemplo.json",
        help="Arquivo JSON com os dados da instancia.",
    )
    parser.add_argument(
        "--config",
        default=RAIZ_PROJETO / "configuracoes" / "baseline.json",
        help="Arquivo JSON com a configuração do AG.",
    )
    parser.add_argument("--max-evaluations", type=int, help="Limite de avaliações efetivas.")
    parser.add_argument("--seed", type=int, default=42, help="Semente da execução.")
    parser.add_argument(
        "--output",
        default=None,
        help="Arquivo JSON de saida (ou diretorio de destino quando usado com --all).",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Executa todas as instancias JSON presentes em solucaoAlternativa/dados.",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Exibe também o resumo detalhado da execução no terminal.",
    )
    return parser.parse_args()


def _derive_text_path(output_path: str | Path) -> Path:
    path = Path(output_path)
    if path.suffix:
        return path.with_suffix(".txt")
    return Path(f"{path}.txt")


def execute_instance(
    instance_path: str | Path,
    output_path: str | Path,
    configuracao: dict[str, Any],
    *,
    time_limit: float | None,
    max_evaluations: int | None,
    seed: int,
    verbose: bool,
) -> None:
    """Executa o AG para uma instancia e persiste JSON e TXT."""
    json_output = Path(output_path)
    text_output = _derive_text_path(output_path)

    try:
        instance = load_instance(instance_path)
    except ValueError as error:
        raw_data = json.loads(Path(instance_path).read_text(encoding="utf-8"))
        save_invalid_instance_results(
            json_output,
            text_output,
            raw_data,
            str(error),
        )
        print(f"Resultados (validacao previa) salvos em: {json_output} e {text_output}")
        return

    if verbose:
        print(instance)

    max_sem_melhora = None if (max_evaluations is not None and time_limit is None) else 1000
    result = run_genetic(
        instance,
        configuracao,
        time_limit=time_limit,
        tol_melhora=DEFAULT_TOL_MELHORA,
        max_sem_melhora=max_sem_melhora,
        max_evaluations=max_evaluations,
        seed=seed,
        verbose=verbose,
    )
    record = build_ga_result_record(
        result,
        configuracao,
        seed=seed,
        time_limit=time_limit,
        max_evaluations=max_evaluations,
        tol_melhora=DEFAULT_TOL_MELHORA,
        max_sem_melhora=max_sem_melhora,
    )
    results = [record]
    save_results(json_output, instance, results)
    save_text_results(text_output, instance, results)
    print(f"Resultados salvos em: {json_output} e {text_output}")


def main() -> None:
    args = parse_arguments()
    configuracao = carregar_configuracao(args.config)
    verbose = args.verbose

    if args.all:
        if args.output is not None:
            output_dir = Path(args.output)
            if output_dir.suffix.lower() in {".json", ".txt"} or (
                output_dir.exists() and output_dir.is_file()
            ):
                raise SystemExit(
                    "Erro: com --all, --output deve indicar um diretorio de destino, nao um arquivo."
                )
            output_dir.mkdir(parents=True, exist_ok=True)
        else:
            output_dir = RESULTS_DIR

        for instance_file in sorted(DATA_DIR.glob("*.json")):
            target_output = output_dir / f"resultado_ag_{instance_file.stem}.json"
            execute_instance(
                instance_file,
                target_output,
                configuracao,
                time_limit=args.time_limit,
                max_evaluations=args.max_evaluations,
                seed=args.seed,
                verbose=verbose,
            )
            if instance_file.name == "instancia_exemplo.json" and args.output is None:
                default_txt = _derive_text_path(DEFAULT_OUTPUT)
                target_txt = _derive_text_path(target_output)
                DEFAULT_OUTPUT.write_text(
                    target_output.read_text(encoding="utf-8"),
                    encoding="utf-8",
                )
                default_txt.write_text(
                    target_txt.read_text(encoding="utf-8"),
                    encoding="utf-8",
                )
        return

    output_path = args.output if args.output is not None else DEFAULT_OUTPUT
    execute_instance(
        args.instance,
        output_path,
        configuracao,
        time_limit=args.time_limit,
        max_evaluations=args.max_evaluations,
        seed=args.seed,
        verbose=verbose,
    )


if __name__ == "__main__":
    main()
