"""Executa o AG para uma instância de alocação de pools em SRAM."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

try:
    # Quando chamado como modulo, os imports relativos preservam a estrutura do pacote.
    from .configuracao import carregar_configuracao
    from .data_loader import load_instance
    from .geneticAlg import run_genetic

except ImportError:
    # Quando chamado como arquivo, a raiz do projeto entra no sys.path.
    project_root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(project_root))
    from codigos.configuracao import carregar_configuracao
    from codigos.data_loader import load_instance
    from codigos.geneticAlg import run_genetic


RAIZ_PROJETO = Path(__file__).resolve().parents[1]


def parse_arguments() -> argparse.Namespace:
    """Lê a instância, a configuração e os controles de execução."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--time-limit", type=float, default=None)
    parser.add_argument(
        "--instance",
        default=RAIZ_PROJETO / "dados" / "instancia_exemplo.json",
        help="Arquivo JSON com os dados da instancia.",
    )
    parser.add_argument(
        "--config",
        default=RAIZ_PROJETO / "configuracoes" / "baseline.json",
        help="Arquivo JSON com a configuração do AG.",
    )
    parser.add_argument("--max-evaluations", type=int, help="Limite de avaliações efetivas.")
    parser.add_argument("--seed", type=int, default=42, help="Semente da execução.")
    parser.add_argument("--output", help=argparse.SUPPRESS)
    return parser.parse_args()


def main() -> None:
    args = parse_arguments()
    instance = load_instance(args.instance)
    print(instance)
    configuracao = carregar_configuracao(args.config)
    controles = {}
    if args.max_evaluations is not None and args.time_limit is None:
        controles["max_sem_melhora"] = None

    run_genetic(
        instance,
        configuracao,
        time_limit=args.time_limit,
        max_evaluations=args.max_evaluations,
        seed=args.seed,
        **controles,
    )


if __name__ == "__main__":
    main()
