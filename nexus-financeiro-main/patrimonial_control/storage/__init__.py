"""
Módulo de storage do Nexus Financeiro.
Responsável pelo acesso aos datasets históricos (CSV).
"""

from .history import (
    carregar_historico_classe,
    carregar_historico_ativo
)

__all__ = [
    'carregar_historico_classe',
    'carregar_historico_ativo'
]
