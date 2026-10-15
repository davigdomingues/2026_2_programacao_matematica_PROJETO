"""Implementacao modular da solucao exata.

O pacote separa os dados e a formulacao comum dos adaptadores Gurobi e SCIP,
da interface de linha de comando e da persistencia dos resultados.
"""

from .model import Instance, sample_instance

__all__ = ["Instance", "sample_instance"]
