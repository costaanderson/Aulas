"""
Enriquecimento de carteira com dados de mercado.
Cruza posições do PDF com fundamentus (FIIs listados) e yfinance (ações).
Calcula renda mensal projetada por ativo.
"""

import logging
import pandas as pd


def enriquecer_carteira(
    df_positions: pd.DataFrame,
    df_fiis_market: pd.DataFrame,
    df_acoes_market: pd.DataFrame,
    df_rendimentos: pd.DataFrame,
) -> pd.DataFrame:
    """
    Enriquece as posições do PDF com dados de mercado por tipo.

    Args:
        df_positions:   saída do PositionParser.extract()
        df_fiis_market: saída do FiisMarket.fetch()
        df_acoes_market: saída do AcoesMarket.fetch()
        df_rendimentos: saída do PositionParser.extract_rendimentos()

    Returns:
        DataFrame enriquecido com colunas adicionais de mercado e renda_mensal_projetada.
    """
    logger = logging.getLogger(__name__)

    if df_positions is None or df_positions.empty:
        return pd.DataFrame()

    df = df_positions.copy()

    # --- FIIs listados: enriquecer via fundamentus ---
    mask_fii_listado = df['tipo'] == 'FII_listado'
    if mask_fii_listado.any() and not df_fiis_market.empty:
        market_cols = ['ticker', 'segmento', 'dy', 'pvp', 'liquidez', 'vacancia', 'cap_rate']
        market_available = [c for c in market_cols if c in df_fiis_market.columns]
        df_fiis_sub = df_fiis_market[market_available].copy()
        df_fiis_sub['ticker'] = df_fiis_sub['ticker'].str.upper()

        df.loc[mask_fii_listado, 'ticker_upper'] = df.loc[mask_fii_listado, 'ticker'].str.upper()
        df = df.merge(
            df_fiis_sub.rename(columns={'ticker': 'ticker_upper'}),
            on='ticker_upper', how='left'
        )
        df = df.drop(columns=['ticker_upper'], errors='ignore')

        # Renda projetada: saldo * dy / 12
        mask_com_dy = mask_fii_listado & df['dy'].notna() & df['saldo'].notna()
        df.loc[mask_com_dy, 'renda_mensal_projetada'] = df.loc[mask_com_dy, 'saldo'] * df.loc[mask_com_dy, 'dy'] / 12
        df.loc[mask_fii_listado, 'renda_confianca'] = 'alta'

    # --- FIIs fechados: usar rendimentos das movimentações ---
    mask_fii_fechado = df['tipo'] == 'FII_fechado'
    if mask_fii_fechado.any() and not df_rendimentos.empty:
        df_rend = df_rendimentos.copy()
        df_rend['ticker_ou_nome'] = df_rend['ticker_ou_nome'].str.upper()

        for idx in df[mask_fii_fechado].index:
            ticker = str(df.at[idx, 'ticker'] or '').upper()
            nome = str(df.at[idx, 'nome'] or '').upper()
            saldo = df.at[idx, 'saldo']

            # Busca por ticker ou parte do nome
            match = df_rend[
                df_rend['ticker_ou_nome'].str.contains(ticker[:6], na=False)
                | df_rend['ticker_ou_nome'].apply(lambda x: x[:6] in nome)
            ]

            if not match.empty and saldo and saldo > 0:
                renda = float(match['renda_mensal'].iloc[0])
                df.at[idx, 'renda_mensal_projetada'] = renda
                df.at[idx, 'dy'] = (renda * 12) / saldo
                df.at[idx, 'renda_confianca'] = match['renda_confianca'].iloc[0]
            else:
                df.at[idx, 'renda_confianca'] = 'baixa'

    # --- Ações e BDRs: enriquecer via yfinance ---
    mask_acao = df['tipo'].isin(['acao', 'BDR'])
    if mask_acao.any() and not df_acoes_market.empty:
        acoes_cols = ['ticker', 'preco_atual', 'ma50', 'ma200', 'sinal_tendencia', 'pl', 'dy']
        acoes_available = [c for c in acoes_cols if c in df_acoes_market.columns]
        df_acoes_sub = df_acoes_market[acoes_available].copy()
        df_acoes_sub['ticker'] = df_acoes_sub['ticker'].str.upper()

        df.loc[mask_acao, 'ticker_upper'] = df.loc[mask_acao, 'ticker'].str.upper()
        df = df.merge(
            df_acoes_sub.rename(columns={'ticker': 'ticker_upper'}),
            on='ticker_upper', how='left', suffixes=('', '_acao')
        )
        df = df.drop(columns=['ticker_upper'], errors='ignore')

        # Renda de ações (JCP/dividendos): saldo * dy / 12 se disponível
        mask_acao_dy = mask_acao & df['dy'].notna() & df['saldo'].notna()
        df.loc[mask_acao_dy, 'renda_mensal_projetada'] = (
            df.loc[mask_acao_dy, 'saldo'] * df.loc[mask_acao_dy, 'dy'] / 12
        )
        df.loc[mask_acao, 'renda_confianca'] = 'alta'

    # Garantir colunas existam
    for col in ['segmento', 'dy', 'pvp', 'liquidez', 'vacancia',
                'ma50', 'ma200', 'sinal_tendencia', 'pl',
                'renda_mensal_projetada', 'renda_confianca']:
        if col not in df.columns:
            df[col] = None

    logger.info(f'enriquecimento: {len(df)} posições processadas')
    return df


def calcular_renda_total(df_enriquecido: pd.DataFrame) -> dict:
    """
    Agrega a renda mensal projetada de todos os ativos com dado disponível.
    Detecta concentração quando um ativo representa >30% da renda total.

    Returns:
        dict com renda_total_mensal, renda_fiis_listados, renda_fiis_fechados,
        renda_acoes, alerta_concentracao (ou None)
    """
    resultado = {
        'renda_total_mensal': 0.0,
        'renda_fiis_listados': 0.0,
        'renda_fiis_fechados': 0.0,
        'renda_acoes': 0.0,
        'alerta_concentracao': None,
    }

    if df_enriquecido is None or df_enriquecido.empty:
        return resultado

    df = df_enriquecido.copy()
    df['renda_mensal_projetada'] = pd.to_numeric(df.get('renda_mensal_projetada', 0), errors='coerce').fillna(0)

    resultado['renda_fiis_listados'] = float(
        df[df['tipo'] == 'FII_listado']['renda_mensal_projetada'].sum()
    )
    resultado['renda_fiis_fechados'] = float(
        df[df['tipo'] == 'FII_fechado']['renda_mensal_projetada'].sum()
    )
    resultado['renda_acoes'] = float(
        df[df['tipo'].isin(['acao', 'BDR'])]['renda_mensal_projetada'].sum()
    )
    resultado['renda_total_mensal'] = (
        resultado['renda_fiis_listados']
        + resultado['renda_fiis_fechados']
        + resultado['renda_acoes']
    )

    # Detectar concentração
    total = resultado['renda_total_mensal']
    if total > 0:
        df_com_renda = df[df['renda_mensal_projetada'] > 0].copy()
        df_com_renda['pct_renda'] = df_com_renda['renda_mensal_projetada'] / total
        concentrado = df_com_renda[df_com_renda['pct_renda'] > 0.30]
        if not concentrado.empty:
            row = concentrado.iloc[0]
            ticker_val = row.get('ticker')
            nome_val = row.get('nome')
            ticker = (ticker_val if ticker_val and str(ticker_val) != 'nan' else None) \
                     or (nome_val if nome_val and str(nome_val) != 'nan' else 'desconhecido')
            pct = row['pct_renda'] * 100
            resultado['alerta_concentracao'] = f'{ticker} representa {pct:.0f}% da renda total'

    return resultado
