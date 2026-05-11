"""
Schemas Pydantic para validação do output do Agente Analista.
Garante que dados malformados não chegam ao pipeline de cálculo.
"""

from typing import List, Optional
from pydantic import BaseModel, field_validator
import pandas as pd


class PosicaoAtivo(BaseModel):
    nome: str
    classe: str
    saldo: float
    ticker: Optional[str] = None
    quantidade: Optional[float] = None
    aloc_porc: Optional[float] = None
    rent_mes: Optional[float] = None
    rent_ano: Optional[float] = None

    @field_validator('saldo')
    @classmethod
    def saldo_positivo(cls, v):
        if v <= 0:
            raise ValueError(f'saldo deve ser positivo, recebido: {v}')
        return v


class Rendimento(BaseModel):
    ticker_ou_nome: str
    renda_mensal: float

    @field_validator('renda_mensal')
    @classmethod
    def renda_positiva(cls, v):
        if v <= 0:
            raise ValueError(f'renda_mensal deve ser positiva, recebida: {v}')
        return v


class RelatorioAnalista(BaseModel):
    posicoes: List[PosicaoAtivo]
    rendimentos: List[Rendimento] = []

    def to_dataframe(self) -> tuple[pd.DataFrame, pd.DataFrame]:
        """
        Converte posicoes e rendimentos para DataFrames compatíveis
        com o pipeline de cálculo existente.

        Returns:
            (df_positions, df_rendimentos)
        """
        df_positions = pd.DataFrame([p.model_dump() for p in self.posicoes])

        # Classificar tipo por heurística (mesma lógica do PositionParser)
        if not df_positions.empty:
            df_positions['tipo'] = df_positions.apply(_classificar_tipo, axis=1)

        df_rendimentos = pd.DataFrame([r.model_dump() for r in self.rendimentos]) \
            if self.rendimentos else \
            pd.DataFrame(columns=['ticker_ou_nome', 'renda_mensal'])

        if not df_rendimentos.empty:
            df_rendimentos['renda_confianca'] = 'media'

        return df_positions, df_rendimentos


def _classificar_tipo(row) -> str:
    """Heurística de classificação idêntica ao PositionParser."""
    import re
    ticker = str(row.get('ticker') or '')
    nome = str(row.get('nome') or '').upper()
    nome_up = nome.upper()

    if 'FII' in nome_up and any(k in nome_up for k in ['FEEDER', 'FECHADO', 'RL', 'PRIME']):
        return 'FII_fechado'
    if not ticker:
        return 'fundo_aberto'
    if re.search(r'[A-Z]{4}(33|34)$', ticker):
        return 'BDR'
    if ticker.endswith('11'):
        return 'FII_listado'
    if re.search(r'[A-Z]{4}[3-9]$', ticker):
        return 'acao'
    return 'outro'
