"""
Módulo de acesso a dados históricos.
Responsável pela leitura dos datasets CSV de histórico.
"""

import os
import pandas as pd
from config import settings


def carregar_historico_classe(storage_dir=None):
    """
    Carrega histórico de classe.
    
    Args:
        storage_dir: Diretório de storage (usa settings por padrão)
        
    Returns:
        pd.DataFrame: Histórico de classe
    """
    if storage_dir is None:
        storage_dir = settings.STORAGE['directory']
    
    historico_path = os.path.join(storage_dir, 'historico_classe.csv')
    
    if os.path.exists(historico_path):
        return pd.read_csv(historico_path)
    else:
        return pd.DataFrame()


def carregar_historico_ativo(storage_dir=None):
    """
    Carrega histórico de ativo.
    
    Args:
        storage_dir: Diretório de storage (usa settings por padrão)
        
    Returns:
        pd.DataFrame: Histórico de ativo
    """
    if storage_dir is None:
        storage_dir = settings.STORAGE['directory']
    
    historico_path = os.path.join(storage_dir, 'historico_ativo.csv')
    
    if os.path.exists(historico_path):
        return pd.read_csv(historico_path)
    else:
        return pd.DataFrame()
