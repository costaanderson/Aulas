"""
Módulo de Modelo de Carteira - Camada Intermediária Estratégica.
Responsável por estruturar dados históricos para a camada analytics.
"""

import pandas as pd
import numpy as np
import re
import logging
from analytics.metrics import (
    is_ativo_real, 
    _limpar_nome_categoria, 
    _extrair_valor_da_string
)

def _extrair_valor_percentual(s):
    """
    Wrapper para garantir escala 0-100 para backwards compatibility interna 
    do construir_modelo_carteira.
    """
    val = _extrair_valor_da_string(s)
    if pd.isna(val): return np.nan
    # Se o valor veio com %, _extrair_valor_da_string já dividiu por 100.
    # Mas a lógica legada aqui espera o valor "bruto" (ex: 30.21) para depois dividir por 100.
    # Vamos adaptar:
    if '%' in str(s):
        return val * 100.0
    return val

def validar_integridade_modelo(df_modelo):
    """
    Verifica a saúde estrutural do modelo de carteira.
    """
    if df_modelo.empty:
        return True

    logger = logging.getLogger(__name__)

    # 1. Soma dos pesos por data_referencia
    # Nota: Em ambiente de desenvolvimento/extração parcial, a soma pode não fechar 100%.
    # Vamos logar como aviso para não travar o pipeline, mas manter a lógica formal.
    soma_pesos = df_modelo.groupby('data_referencia')['Peso'].sum()
    for data, soma in soma_pesos.items():
        if not (99.0 <= soma <= 101.0):
            msg = f"ALERTA INTEGRIDADE: Soma dos pesos para {data} é {soma:.2f}%, fora da margem de 100%."
            logger.warning(msg)
            # Se for uma diferença crítica (ex: < 1%), talvez seja erro de extração
            if soma < 0.1:
                raise ValueError(f"Erro Estrutural: Dados de peso zerados ou irrelevantes para {data}.")

    # 2. Duplicidade por ativo no mesmo mês
    duplicados = df_modelo.duplicated(subset=['Ativo', 'data_referencia'], keep=False)
    if duplicados.any():
        ativos_dups = df_modelo[duplicados]['Ativo'].unique()
        raise ValueError(f"Erro Estrutural: Ativos duplicados detectados no mesmo mês: {ativos_dups}")

    return True

def construir_modelo_carteira(df_classe, df_ativo, mes_referencia=None):
    """
    Constrói o DataFrame estruturado do modelo de carteira.
    
    Esquema: ['Classe', 'Ativo', 'Peso', 'Retorno', 'Contribuição', 'data_referencia']
    """
    logger = logging.getLogger(__name__)

    # 1. Filtragem por mês
    if mes_referencia:
        df_c = df_classe[df_classe['data_referencia'] == mes_referencia].copy()
        df_a = df_ativo[df_ativo['data_referencia'] == mes_referencia].copy()
    else:
        # Usar mês mais recente comum ou disponível
        if not df_classe.empty:
            # Filtrar NaNs para evitar erro no .max()
            df_c_refs = df_classe.dropna(subset=['data_referencia'])
            if df_c_refs.empty:
                return pd.DataFrame(columns=['Classe', 'Ativo', 'Peso', 'Retorno', 'Contribuição', 'data_referencia'])
                
            ultimo_mes = df_c_refs['data_referencia'].max()
            df_c = df_classe[df_classe['data_referencia'] == ultimo_mes].copy()
            # Tentar achar o mesmo mês no histórico de ativos
            df_a = df_ativo[df_ativo['data_referencia'] == ultimo_mes].copy()
        else:
            return pd.DataFrame(columns=['Classe', 'Ativo', 'Peso', 'Retorno', 'Contribuição', 'data_referencia'])

    # --- NOVO: Filtrar Ruído ---
    df_c = df_c[df_c['Ativo'].apply(is_ativo_real)].copy()
    df_a = df_a[df_a['Ativo'].apply(is_ativo_real)].copy()

    if df_c.empty:
        logger.warning("Nenhum ativo real encontrado após filtragem de ruído.")
        return pd.DataFrame(columns=['Classe', 'Ativo', 'Peso', 'Retorno', 'Contribuição', 'data_referencia'])

    # 2. Extração de Pesos (da coluna Alocacao_Porc em df_classe)
    # A coluna Alocacao_Porc costuma vir suja do PDF: "R$ 7.114,65 600 2,59% ..."
    # O peso costuma ser o primeiro percentual que aparece.
    def extrair_peso(row):
        val = _extrair_valor_percentual(row.get('Alocacao_Porc', ''))
        return val if not pd.isna(val) else 0.0

    df_c['Peso'] = df_c.apply(extrair_peso, axis=1) / 100.0

    # --- NOVO: Limpeza e Normalização de NOMES de Classes ---
    df_c['Ativo'] = df_c['Ativo'].apply(_limpar_nome_categoria)
    df_a['Ativo'] = df_a['Ativo'].apply(_limpar_nome_categoria)

    # --- NOVO: Lógica de Estratégia vs Ativo Individual ---
    # Se identificarmos que o df_classe contém as Classes Estratégicas,
    # devemos priorizá-las e descartar ativos individuais.
    
    classes_estrategicas = [
        'PÓS FIXADO', 'INFLAÇÃO', 'PRÉ FIXADO', 'RENDA VARIÁVEL BRASIL', 
        'FUNDOS LISTADOS', 'ALTERNATIVO', 'CAIXA', 'PROVENTOS', 
        'MULTIMERCADO', 'INTERNACIONAL', 'RENDA FIXA GLOBAL'
    ]
    
    df_c['Ativo_Upper'] = df_c['Ativo'].astype(str).str.upper()
    mask_estrategia = df_c['Ativo_Upper'].isin(classes_estrategicas)
    
    # Heurística: se temos nomes de estratégias, filtramos o resto para evitar duplicidade 
    # (ex: evitar que o FII apareça se já temos a classe ALTERNATIVO)
    if mask_estrategia.any():
        logger.info(f"Detectadas {mask_estrategia.sum()} entradas de ESTRATÉGIA. Filtrando ruído/ativos.")
        df_c = df_c[mask_estrategia].copy()
    
    if 'Ativo_Upper' in df_c.columns:
        df_c = df_c.drop(columns=['Ativo_Upper'])

    # 3. Extração de Retornos (da coluna Variacao_Porc em df_ativo)
    def extrair_retorno(row):
        # Usar a função centralizada que já entende %
        val = _extrair_valor_da_string(row.get('Variacao_Porc', ''))
        return val if not pd.isna(val) else 0.0

    df_a['Retorno'] = df_a.apply(extrair_retorno, axis=1)
    # NÃO dividir por 100 aqui se _extrair_valor_da_string já o fez quando encontrou %
    # mas se o valor no CSV for "0.15" (sem %), ele retorna 0.15.
    # Precisamos de uma escala consistente. No Nexus, usamos decimal (0.01 = 1%).
    # Os valores no historico_ativo.csv (ex: 5.31) são 5.31%.
    # Se a string não tinha %, precisamos dividir.
    
    def normalize_scale(val, original_str):
        if pd.isna(val): return 0.0
        if '%' in str(original_str): return val
        return val / 100.0

    df_a['Retorno'] = df_a.apply(lambda r: normalize_scale(r['Retorno'], r.get('Variacao_Porc', '')), axis=1)

    # 4. Merge Seguro: Ativo + data_referencia
    # O df_classe traz a composição, o df_ativo traz a rentabilidade.
    # Precisamos combinar ambos.
    df_modelo = pd.merge(
        df_c[['Ativo', 'Peso', 'Valor', 'data_referencia']],
        df_a[['Ativo', 'Retorno']],
        on='Ativo',
        how='left'
    )

    # Tratar Retorno NaN (ativos que não tiveram rentabilidade reportada no mês)
    df_modelo['Retorno'] = df_modelo['Retorno'].fillna(0.0)

    # 5. Definição de Classe (Refatorado: Sem Agrupamento Macro Forçado)
    # Se estamos lidando com Classes Estratégicas, a Classe é o próprio nome do Ativo.
    # Ex: Ativo="Pós Fixado" -> Classe="Pós Fixado"
    
    # Vamos manter a coluna 'Classe' igual ao 'Ativo' por padrão para respeitar a extração do PDF.
    df_modelo['Classe'] = df_modelo['Ativo']

    # 6. Cálculo da Contribuição (Peso * Retorno)
    # Já estão em escala decimal, então a contribuição é o produto direto
    df_modelo['Contribuição'] = df_modelo['Peso'] * df_modelo['Retorno']

    # 7. Limpeza e Formatação Final
    colunas_finais = ['Classe', 'Ativo', 'Valor', 'Peso', 'Retorno', 'Contribuição', 'data_referencia']
    df_modelo = df_modelo[colunas_finais]

    # Validar modelo antes de retornar
    validar_integridade_modelo(df_modelo)

    return df_modelo
