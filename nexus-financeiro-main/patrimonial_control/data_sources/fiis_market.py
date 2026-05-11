"""
Coleta dados de mercado de FIIs listados via yfinance.
"""

import logging
import pandas as pd


class FiisMarket:
    """Busca e normaliza dados de FIIs listados via yfinance."""

    def __init__(self):
        self.logger = logging.getLogger(__name__)

    def fetch(self, tickers: list = None) -> pd.DataFrame:
        """
        Busca dados de mercado para FIIs listados via yfinance.

        Args:
            tickers: lista de tickers FII (ex: ['MXRF11', 'KNCR11']).
                     Obrigatório — retorna vazio se não fornecido.

        Returns:
            DataFrame com colunas: ticker, cotacao, dy, pvp, liquidez
            Retorna DataFrame vazio em caso de falha.
        """
        if not tickers:
            return pd.DataFrame(columns=['ticker', 'cotacao', 'dy', 'pvp', 'liquidez'])

        try:
            import yfinance as yf
        except ImportError:
            self.logger.error('yfinance não instalado — execute: pip install yfinance')
            return pd.DataFrame()

        rows = []
        for ticker in tickers:
            ticker_yf = ticker.upper()
            if not ticker_yf.endswith('.SA'):
                ticker_yf += '.SA'
            try:
                ativo = yf.Ticker(ticker_yf)
                info = ativo.info or {}

                preco = info.get('currentPrice') or info.get('regularMarketPrice')
                dy_raw = info.get('dividendYield')
                pvp_raw = info.get('priceToBook')
                volume = info.get('averageVolume') or info.get('volume')

                # yfinance retorna DY de FIIs BR como percentual (ex: 12.41 = 12,41%)
                # converter para decimal para consistência com o restante do sistema
                dy = float(dy_raw) / 100.0 if dy_raw else None

                rows.append({
                    'ticker': ticker.upper(),
                    'cotacao': float(preco) if preco else None,
                    'dy': dy,
                    'pvp': float(pvp_raw) if pvp_raw else None,
                    'liquidez': float(volume) if volume else None,
                })
            except Exception as e:
                self.logger.warning(f'FiisMarket: erro ao buscar {ticker}: {e}')
                rows.append({'ticker': ticker.upper(), 'cotacao': None, 'dy': None, 'pvp': None, 'liquidez': None})

        if not rows:
            return pd.DataFrame(columns=['ticker', 'cotacao', 'dy', 'pvp', 'liquidez'])

        df = pd.DataFrame(rows)
        self.logger.info(f'FiisMarket: {len(df)} FIIs carregados via yfinance')
        return df

    def filter_by_tickers(self, df_market: pd.DataFrame, tickers: list) -> pd.DataFrame:
        """Filtra o DataFrame de mercado pelos tickers fornecidos."""
        if df_market.empty or not tickers:
            return pd.DataFrame()
        tickers_upper = [t.upper() for t in tickers if t]
        return df_market[df_market['ticker'].str.upper().isin(tickers_upper)].copy()

    def median_dy_by_segment(self, df_market: pd.DataFrame) -> pd.Series:
        """
        Calcula a mediana de DY por segmento.
        Exclui segmentos com menos de 3 FIIs.
        """
        if df_market.empty or 'segmento' not in df_market.columns or 'dy' not in df_market.columns:
            return pd.Series(dtype=float)

        counts = df_market.groupby('segmento')['dy'].count()
        valid_segments = counts[counts >= 3].index
        df_valid = df_market[df_market['segmento'].isin(valid_segments)]
        return df_valid.groupby('segmento')['dy'].median()
