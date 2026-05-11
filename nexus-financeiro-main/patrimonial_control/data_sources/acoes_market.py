"""
Coleta dados de mercado de ações brasileiras via yfinance.
Retorna MA50, MA200, P/L, DY e sinal de tendência por ticker.
"""

import logging
import pandas as pd


class AcoesMarket:
    """Busca dados de ações via yfinance."""

    def __init__(self):
        self.logger = logging.getLogger(__name__)

    def fetch(self, tickers: list) -> pd.DataFrame:
        """
        Busca dados de mercado para uma lista de tickers de ações brasileiras.

        Args:
            tickers: lista de tickers (ex: ['ITUB4', 'PRIO3'])

        Returns:
            DataFrame com colunas: ticker, preco_atual, ma50, ma200,
            sinal_tendencia, pl, dy
            Retorna DataFrame vazio em caso de falha total.
        """
        if not tickers:
            return pd.DataFrame()

        try:
            import yfinance as yf
        except ImportError:
            self.logger.error('yfinance não instalado — execute: pip install yfinance')
            return pd.DataFrame()

        rows = []
        # yfinance espera tickers BR com sufixo .SA
        for ticker in tickers:
            ticker_yf = ticker.upper()
            if not ticker_yf.endswith('.SA'):
                ticker_yf = ticker_yf + '.SA'

            try:
                ativo = yf.Ticker(ticker_yf)
                hist = ativo.history(period='1y')

                if hist.empty:
                    self.logger.warning(f'yfinance: sem dados para {ticker}')
                    continue

                preco_atual = float(hist['Close'].iloc[-1])
                ma50 = float(hist['Close'].tail(50).mean()) if len(hist) >= 50 else None
                ma200 = float(hist['Close'].tail(200).mean()) if len(hist) >= 200 else None

                if ma50 is not None and ma200 is not None:
                    sinal = 'alta' if ma50 > ma200 else 'baixa'
                else:
                    sinal = 'indefinido'

                info = ativo.info or {}
                pl = info.get('trailingPE') or info.get('forwardPE')
                dy_raw = info.get('dividendYield')
                dy = float(dy_raw) if dy_raw else None

                rows.append({
                    'ticker': ticker.upper(),
                    'preco_atual': preco_atual,
                    'ma50': ma50,
                    'ma200': ma200,
                    'sinal_tendencia': sinal,
                    'pl': float(pl) if pl else None,
                    'dy': dy,
                })

            except Exception as e:
                self.logger.warning(f'yfinance: erro ao buscar {ticker}: {e}')
                continue

        if not rows:
            return pd.DataFrame(columns=['ticker', 'preco_atual', 'ma50', 'ma200', 'sinal_tendencia', 'pl', 'dy'])

        self.logger.info(f'AcoesMarket: {len(rows)}/{len(tickers)} ações carregadas')
        return pd.DataFrame(rows)
