"""
Módulo utilitário para controle de debug e salvamento de tabelas intermediárias.
"""

import os
import logging
import pandas as pd
from config import settings

def salvar_debug(df: pd.DataFrame, nome_arquivo: str, categoria: str = "raw") -> None:
    """
    Salva um DataFrame para debug se a flag DEBUG estiver ativa em settings.py.
    
    Args:
        df: DataFrame a ser salvo.
        nome_arquivo: Nome do arquivo (ex: 'tabela_1.csv').
        categoria: 'raw' para tabelas brutas, 'normalized' para tabelas tratadas.
    """
    # Se DEBUG for False -> retornar imediatamente
    if not getattr(settings, 'DEBUG', False):
        return
        
    # Definir diretório baseado na categoria
    if categoria == "raw":
        base_path = settings.RAW_TABLES_DIR
    elif categoria == "normalized":
        base_path = settings.NORMALIZED_TABLES_DIR
    else:
        # Fallback para a pasta raiz de debug se a categoria for desconhecida
        base_path = settings.DEBUG_PATH
        
    # Criar automaticamente a estrutura de pastas
    os.makedirs(base_path, exist_ok=True)
    
    # Garantir extensão .csv
    if not nome_arquivo.lower().endswith('.csv'):
        nome_arquivo += '.csv'
        
    full_path = os.path.join(base_path, nome_arquivo)
    
    try:
        # Salvar o CSV dentro da categoria correta
        df.to_csv(full_path, index=False)
        # logging.info(f"DEBUG: Arquivo salvo em {full_path}") # Comentado para evitar poluição no console
    except Exception as e:
        logger = logging.getLogger(__name__)
        logger.error(f"Erro ao salvar arquivo de debug {full_path}: {e}")
