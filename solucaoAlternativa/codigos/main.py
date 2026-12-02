"""Executa o AG para uma instancia de alocacao de pools em SRAM e grava JSON e TXT."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

try:
    from .configuracao import carregar_configuracao
    from .data_loader import load_instance
    from .geneticAlg import run_genetic
    from .model import Instance
    from .output import (
        build_ga_result_record,
        save_invalid_instance_results,
        save_results,
        save_text_results,
    )
except ImportError:
    project_root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(project_root))
    from codigos.configuracao import carregar_configuracao
    from codigos.data_loader import load_instance
    from codigos.geneticAlg import run_genetic
    from codigos.model import Instance
    from codigos.output import (
        build_ga_result_record,
        save_invalid_instance_results,
        save_results,
        save_text_results,
    )


RAIZ_PROJETO = Path(__file__).resolve().parents[1]
PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = RAIZ_PROJETO / "dados"
RESULTS_DIR = RAIZ_PROJETO / "resultados"
EXACT_RESULTS_DIR = PROJECT_ROOT / "solucaoExata" / "resultados"
DEFAULT_OUTPUT = RESULTS_DIR / "resultados_ag.json"
DEFAULT_TOL_MELHORA = 1e-6
DEFAULT_MAX_SEM_MELHORA = 150


def parse_arguments() -> argparse.Namespace:
    """Le a instancia, a configuracao e os controles de execucao."""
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
        help="Arquivo JSON com a configuracao do AG.",
    )
    parser.add_argument("--generations", type=int, default=10000)
    parser.add_argument("--tol", type=float, default=DEFAULT_TOL_MELHORA)
    parser.add_argument("--max-sem-melhora", type=int, default=None)
    parser.add_argument("--max-evaluations", type=int, help="Limite de avaliacoes efetivas.")
    parser.add_argument("--seed", type=int, default=42, help="Semente da execucao.")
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
        "--inspect",
        action="store_true",
        help="Alias para --verbose com exibicao de mapa espacial e cronograma no terminal.",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Exibe tambem o resumo detalhado da execucao no terminal.",
    )
    return parser.parse_args()


def _resolve_path(raw_path: str | Path) -> Path:
    """Resolve caminhos relativos ou atalhos como ``/dados/instancia_exemplo.json``."""
    candidate = Path(raw_path)
    if candidate.exists():
        return candidate
    normalized = str(raw_path).replace("\\", "/").lstrip("/")
    alt_candidate = RAIZ_PROJETO / normalized
    if alt_candidate.exists():
        return alt_candidate
    return candidate


def _derive_text_path(output_path: str | Path) -> Path:
    path = Path(output_path)
    if path.suffix:
        return path.with_suffix(".txt")
    return Path(f"{path}.txt")


def _same_instance_data(instance: Instance, raw_doc: dict[str, Any]) -> bool:
    """Confirma se o bloco ``instance`` de um resultado exato coincide com a entrada."""
    return (
        raw_doc.get("horizon") == instance.horizon
        and tuple(raw_doc.get("demand", ())) == instance.demand
        and tuple(raw_doc.get("duration", ())) == instance.duration
        and tuple(raw_doc.get("memory", ())) == instance.memory
        and tuple(raw_doc.get("operation_category", ())) == instance.operation_category
        and tuple(raw_doc.get("block_size", ())) == instance.block_size
        and tuple(raw_doc.get("region_capacity", ())) == instance.region_capacity
        and tuple(raw_doc.get("category", ())) == instance.category
        and tuple(raw_doc.get("weights", ())) == instance.weights
        and raw_doc.get("max_pools") == instance.max_pools
    )


def _find_exact_reference(instance_path: Path, instance: Instance) -> float | None:
    """Busca o melhor objetivo exato em ``solucaoExata/resultados/``."""
    ref_file = EXACT_RESULTS_DIR / f"resultado_{instance_path.stem}.json"
    if not ref_file.exists():
        return None
    try:
        doc = json.loads(ref_file.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None

    ref_inst = doc.get("instance")
    if not isinstance(ref_inst, dict) or not _same_instance_data(instance, ref_inst):
        return None

    optimal_objs = [
        float(r["objective"])
        for r in doc.get("results", [])
        if "objective" in r and str(r.get("status", "")).lower() == "optimal"
    ]
    if optimal_objs:
        return min(optimal_objs)

    feasible_objs = [
        float(r["objective"])
        for r in doc.get("results", [])
        if "objective" in r
    ]
    return min(feasible_objs) if feasible_objs else None


def execute_instance(
    instance_path: str | Path,
    output_path: str | Path,
    configuracao: dict[str, Any],
    *,
    time_limit: float | None,
    n_geracoes: int,
    tol_melhora: float,
    max_sem_melhora: int | None,
    max_evaluations: int | None,
    seed: int,
    verbose: bool,
) -> None:
    """Executa o AG para uma instancia e persiste JSON e TXT."""
    resolved_path = _resolve_path(instance_path)
    json_output = Path(output_path)
    text_output = _derive_text_path(output_path)

    try:
        instance = load_instance(resolved_path)
    except ValueError as error:
        raw_data = json.loads(resolved_path.read_text(encoding="utf-8"))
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

    result = run_genetic(
        instance,
        configuracao,
        time_limit=time_limit,
        n_geracoes=n_geracoes,
        tol_melhora=tol_melhora,
        max_sem_melhora=max_sem_melhora,
        max_evaluations=max_evaluations,
        seed=seed,
        verbose=verbose,
    )
    exact_ref = _find_exact_reference(resolved_path, instance)
    record = build_ga_result_record(
        result,
        configuracao,
        seed=seed,
        time_limit=time_limit,
        max_evaluations=max_evaluations,
        tol_melhora=tol_melhora,
        max_sem_melhora=max_sem_melhora,
        exact_ref_obj=exact_ref,
    )
    results = [record]
    save_results(json_output, instance, results)
    save_text_results(text_output, instance, results)
    print(f"Resultados salvos em: {json_output} e {text_output}")


def main() -> None:
    args = parse_arguments()
    configuracao = carregar_configuracao(_resolve_path(args.config))
    verbose = args.verbose or args.inspect

    if args.max_sem_melhora is not None:
        max_sem_melhora: int | None = args.max_sem_melhora
    elif args.max_evaluations is not None and args.time_limit is None:
        max_sem_melhora = None
    else:
        max_sem_melhora = DEFAULT_MAX_SEM_MELHORA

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
                n_geracoes=args.generations,
                tol_melhora=args.tol,
                max_sem_melhora=max_sem_melhora,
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
        n_geracoes=args.generations,
        tol_melhora=args.tol,
        max_sem_melhora=max_sem_melhora,
        max_evaluations=args.max_evaluations,
        seed=args.seed,
        verbose=verbose,
    )


if __name__ == "__main__":
    main()
