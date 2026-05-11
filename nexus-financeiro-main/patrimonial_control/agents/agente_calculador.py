"""
Agente Calculador — sem LLM.
Recebe RelatorioAnalista, converte para DataFrames e executa
todo o pipeline de cálculo existente sem modificações.
"""

import logging

from models.schemas import RelatorioAnalista
from data_sources.fiis_market import FiisMarket
from data_sources.acoes_market import AcoesMarket
from processing.enriquecimento import enriquecer_carteira, calcular_renda_total
from analytics.avaliacao import avaliar_carteira
from analytics.projecao import projetar_patrimonio, projetar_renda_passiva
from storage.history import carregar_historico_classe
from processing.consolidado import atualizar_historico
from processing.modelo_carteira import construir_modelo_carteira
from storage.history import carregar_historico_ativo


class AgenteCalculador:
    """
    Wrapper do pipeline de cálculo existente.
    Recebe RelatorioAnalista e retorna dict com todos os resultados calculados.
    """

    def __init__(self):
        self.logger = logging.getLogger(__name__)

    def executar(self, relatorio_analista: RelatorioAnalista, dataframes_legado: list = None) -> dict:
        """
        Executa o pipeline completo de cálculo.

        Args:
            relatorio_analista: output validado do AgenteAnalista
            dataframes_legado: DataFrames do XPerformanceParser (composição, tabelas)
                               para atualizar o histórico de classes

        Returns:
            dict com df_modelo, df_enriquecido, dict_renda,
            dict_proj_patrimonio, dict_proj_renda
        """
        resultado = {
            'df_modelo': None,
            'df_enriquecido': None,
            'dict_renda': {},
            'dict_proj_patrimonio': {},
            'dict_proj_renda': {},
        }

        # Converter Pydantic → DataFrames
        df_positions, df_rendimentos = relatorio_analista.to_dataframe()
        self.logger.info(
            f'[Calculador] {len(df_positions)} posições e '
            f'{len(df_rendimentos)} rendimentos recebidos do Analista.'
        )

        # Atualizar histórico com tabelas de composição (legado)
        if dataframes_legado:
            try:
                atualizar_historico(dataframes_legado)
                self.logger.info('[Calculador] Histórico atualizado.')
            except Exception as e:
                self.logger.warning(f'[Calculador] Falha ao atualizar histórico: {e}')

        # Construir modelo de carteira
        try:
            df_c = carregar_historico_classe()
            df_a = carregar_historico_ativo()
            if not df_c.empty and not df_a.empty:
                resultado['df_modelo'] = construir_modelo_carteira(df_c, df_a)
                self.logger.info('[Calculador] Modelo de carteira construído.')
        except Exception as e:
            self.logger.warning(f'[Calculador] Falha ao construir modelo: {e}')

        # Enriquecimento de mercado (falha não trava o pipeline)
        try:
            self.logger.info('[Calculador] Enriquecendo com dados de mercado...')
            import pandas as pd

            tickers_fiis = df_positions[
                df_positions['tipo'] == 'FII_listado'
            ]['ticker'].dropna().tolist() if not df_positions.empty else []

            tickers_acoes = df_positions[
                df_positions['tipo'].isin(['acao', 'BDR'])
            ]['ticker'].dropna().tolist() if not df_positions.empty else []

            df_fiis_mkt = FiisMarket().fetch(tickers_fiis)
            df_acoes_mkt = AcoesMarket().fetch(tickers_acoes) if tickers_acoes else pd.DataFrame()

            df_enriquecido = enriquecer_carteira(
                df_positions,
                df_fiis_mkt,
                df_acoes_mkt,
                df_rendimentos,
            )
            df_enriquecido = avaliar_carteira(df_enriquecido)
            resultado['df_enriquecido'] = df_enriquecido
            resultado['dict_renda'] = calcular_renda_total(df_enriquecido)
            self.logger.info('[Calculador] Enriquecimento concluído.')
        except Exception as e:
            self.logger.warning(f'[Calculador] Enriquecimento falhou: {e}')

        # Projeções estratégicas
        try:
            self.logger.info('[Calculador] Calculando projeções...')
            df_c_hist = carregar_historico_classe()
            resultado['dict_proj_patrimonio'] = projetar_patrimonio(df_c_hist)
            if resultado['df_enriquecido'] is not None:
                resultado['dict_proj_renda'] = projetar_renda_passiva(resultado['df_enriquecido'])
        except Exception as e:
            self.logger.warning(f'[Calculador] Projeção falhou: {e}')

        return resultado
