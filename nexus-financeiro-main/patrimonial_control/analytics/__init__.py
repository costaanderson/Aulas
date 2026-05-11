"""
Módulo de Analytics para o Nexus Financeiro.
Contém funções puras para cálculos de métricas financeiras.
"""
from .metrics import (
    preparar_serie_temporal,
    calcular_retorno_acumulado,
    calcular_retorno_mensal_carteira,
    calcular_crescimento_percentual
)
