"""
Pacote de processamento de dados financeiros.
Responsável por normalização de tabelas, consolidação e modelagem de carteira.
"""

from .consolidado import atualizar_historico
from .debug_utils import salvar_debug

__all__ = [
    'atualizar_historico',
    'salvar_debug'
]
