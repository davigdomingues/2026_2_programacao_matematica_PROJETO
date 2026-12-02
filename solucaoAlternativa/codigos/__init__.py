"""Implementacao modular da solucao alternativa.

"""

from .data_loader import load_instance
from .model import Instance

__all__ = ["Instance", "load_instance"]
