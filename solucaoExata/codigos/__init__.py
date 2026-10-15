"""Implementacao modular da solucao exata.

O pacote separa os dados e a formulacao comum dos adaptadores Gurobi e SCIP,
da interface de linha de comando e da persistencia dos resultados.
"""

from .data_loader import load_instance
from .model import Instance

__all__ = ["Instance", "load_instance"]
