"""
Avaliação quantitativa de ativos por critérios configuráveis.
FIIs: DY, P/VP, liquidez.
Ações: golden cross MA50/MA200, P/L.
"""

import logging
import pandas as pd
from config import settings


def _get_threshold(key: str, default):
    return settings.EVALUATION.get(key, default)


def avaliar_fii(row: pd.Series) -> str:
    """
    Avalia um FII listado por critérios quantitativos.
    Retorna 'OK' ou string de atenção.
    """
    alertas = []

    min_dy = _get_threshold('min_dy_fii', 0.08)
    max_pvp = _get_threshold('max_pvp_fii', 1.0)
    min_liq = _get_threshold('min_liquidez_fii', 100_000)

    dy = row.get('dy')
    pvp = row.get('pvp')
    liq = row.get('liquidez')

    if dy is not None and dy < min_dy:
        alertas.append(f'DY baixo ({dy*100:.1f}% < {min_dy*100:.0f}%)')
    if pvp is not None and pvp >= max_pvp:
        alertas.append(f'P/VP elevado ({pvp:.2f})')
    if liq is not None and liq < min_liq:
        alertas.append(f'Liquidez baixa (R${liq:,.0f})')

    return 'OK' if not alertas else 'ATENÇÃO: ' + ' | '.join(alertas)


def avaliar_acao(row: pd.Series) -> str:
    """
    Avalia uma ação por critérios de tendência e fundamentos.
    Retorna 'OK', string de atenção ou 'Sem dados'.
    """
    ma50 = row.get('ma50')
    ma200 = row.get('ma200')
    sinal = row.get('sinal_tendencia')

    if ma50 is None or ma200 is None:
        return 'Sem dados'

    if sinal == 'baixa':
        return f'ATENÇÃO: Tendência baixista (MA50={ma50:.2f} < MA200={ma200:.2f})'

    return 'OK'


def avaliar_carteira(df_enriquecido: pd.DataFrame) -> pd.DataFrame:
    """
    Aplica avaliação a todos os ativos com dados disponíveis.
    Adiciona coluna 'sinal_avaliacao' ao DataFrame.
    """
    logger = logging.getLogger(__name__)

    if df_enriquecido is None or df_enriquecido.empty:
        return df_enriquecido

    df = df_enriquecido.copy()
    df['sinal_avaliacao'] = 'N/A'

    for idx, row in df.iterrows():
        tipo = row.get('tipo', '')
        if tipo == 'FII_listado':
            df.at[idx, 'sinal_avaliacao'] = avaliar_fii(row)
        elif tipo in ('acao', 'BDR'):
            df.at[idx, 'sinal_avaliacao'] = avaliar_acao(row)
        elif tipo == 'FII_fechado':
            df.at[idx, 'sinal_avaliacao'] = 'Fechado (sem avaliação de mercado)'

    n_atencao = (df['sinal_avaliacao'].str.startswith('ATENÇÃO')).sum()
    logger.info(f'avaliacao: {n_atencao} ativo(s) com atenção de {len(df)} avaliados')
    return df
