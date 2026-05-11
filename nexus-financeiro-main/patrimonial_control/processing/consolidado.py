"""
Módulo de consolidação de dados históricos.
Responsável por normalizar tabelas extraídas e atualizar os arquivos CSV de histórico.
"""

import os
import re
import pandas as pd
from datetime import datetime
import logging


def _extrair_data_referencia(dataframes):
    """
    Extrai a data de referência (mês/ano) a partir dos dados das tabelas.
    Retorna no formato 'YYYY-MM'.
    """
    if not dataframes:
        return datetime.now().strftime('%Y-%m')
        
    date_pattern = re.compile(r'(\d{2})/(\d{2})/(\d{4})')
    month_map = {
        'jan': '01', 'fev': '02', 'mar': '03', 'abr': '04', 'mai': '05', 'jun': '06',
        'jul': '07', 'ago': '08', 'set': '09', 'out': '10', 'nov': '11', 'dez': '12'
    }
    
    for df in dataframes:
        text_content = df.head(5).to_string().lower()
        
        # 1. Tentar padrão DD/MM/YYYY
        match = date_pattern.search(text_content)
        if match:
            _, mm, yyyy = match.groups()
            return f"{yyyy}-{mm}"
            
        # 2. Tentar padrão mes/ano (ex: jan/2026)
        for month_name, month_num in month_map.items():
            pattern = rf'{month_name}.*?(\d{4})'
            match = re.search(pattern, text_content)
            if match:
                yyyy = match.group(1)
                return f"{yyyy}-{month_num}"
                
    return datetime.now().strftime('%Y-%m')


def atualizar_historico(dataframes, storage_dir='storage'):
    """
    Atualiza arquivos históricos com novos dados, blindando contra duplicidade.
    """
    if not dataframes:
        return
        
    logger = logging.getLogger(__name__)
    
    # Extrair data de referência dos dados
    data_referencia = _extrair_data_referencia(dataframes)
    data_processamento = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    
    list_comp_norm = []
    list_rent_norm = []
    
    # Tentar identificar cada dataframe da lista
    for df in dataframes:
        is_strategic = False
        if 'Tipo_Registro' in df.columns:
            strategic_mask = df['Tipo_Registro'] == 'Classe_Estrategia'
            if hasattr(strategic_mask, 'any') and strategic_mask.any():
                is_strategic = True
        
        if is_strategic:
            # Já está normalizado pelo parser estratégico
            list_comp_norm.append(df.copy())
            list_rent_norm.append(df.copy())
            continue

        comp = _normalizar_tabela_composicao(df)
        if comp is not None and not comp.empty:
            list_comp_norm.append(comp)
            
        rent = _normalizar_tabela_rentabilidade(df)
        if rent is not None and not rent.empty:
            list_rent_norm.append(rent)
            
    # Concatenar todos os fragmentos encontrados
    df_comp_final = pd.concat(list_comp_norm, ignore_index=True) if list_comp_norm else None
    df_rent_final = pd.concat(list_rent_norm, ignore_index=True) if list_rent_norm else None
            
    try:
        # 1. Atualizar Histórico de Classe (Composição)
        historico_classe_path = os.path.join(storage_dir, 'historico_classe.csv')
        
        if df_comp_final is not None and not df_comp_final.empty:
            from analytics.metrics import _limpar_nome_categoria
            
            if os.path.exists(historico_classe_path) and os.path.getsize(historico_classe_path) > 0:
                historico_classe = pd.read_csv(historico_classe_path)
            else:
                historico_classe = pd.DataFrame()
            
            df_comp_final['data_referencia'] = data_referencia
            df_comp_final['data_processamento'] = data_processamento
            
            # Limpar nomes antes de consolidar
            df_comp_final['Ativo'] = df_comp_final['Ativo'].apply(lambda x: _limpar_nome_categoria(str(x)))
            if not historico_classe.empty and 'Ativo' in historico_classe.columns:
                historico_classe['Ativo'] = historico_classe['Ativo'].apply(lambda x: _limpar_nome_categoria(str(x)))
            
            if 'Tipo_Registro' not in historico_classe.columns:
                historico_classe['Tipo_Registro'] = 'Historico'
                
            historico_classe = pd.concat([historico_classe, df_comp_final], ignore_index=True)
            
            # Ordenar para manter o estratégico como último caso haja conflito
            historico_classe = historico_classe.sort_values(
                ['data_referencia', 'data_processamento', 'Tipo_Registro'], 
                ascending=[True, True, True]
            )
            historico_classe = historico_classe.drop_duplicates(subset=['Ativo', 'data_referencia'], keep='last')
            
            historico_classe = historico_classe.sort_values('data_referencia')
            historico_classe.to_csv(historico_classe_path, index=False)
            print(f"INFO: Histórico de classe atualizado com blindagem (Ref: {data_referencia})")
        
        # 2. Atualizar Histórico de Ativo (Rentabilidade)
        historico_ativo_path = os.path.join(storage_dir, 'historico_ativo.csv')
        
        if df_rent_final is not None and not df_rent_final.empty:
            from analytics.metrics import _limpar_nome_categoria
            
            if os.path.exists(historico_ativo_path) and os.path.getsize(historico_ativo_path) > 0:
                historico_ativo = pd.read_csv(historico_ativo_path)
            else:
                historico_ativo = pd.DataFrame()
            
            df_rent_final['data_referencia'] = data_referencia
            df_rent_final['data_processamento'] = data_processamento
            
            # Normalizar nomes para garantir merge correto
            df_rent_final['Ativo'] = df_rent_final['Ativo'].apply(lambda x: _limpar_nome_categoria(str(x)))
            if not historico_ativo.empty and 'Ativo' in historico_ativo.columns:
                historico_ativo['Ativo'] = historico_ativo['Ativo'].apply(lambda x: _limpar_nome_categoria(str(x)))
            
            # Prioridade: Marcar linhas estratégicas para que ganhem no drop_duplicates
            if 'Tipo_Registro' not in historico_ativo.columns:
                historico_ativo['Tipo_Registro'] = 'Historico'
            
            historico_ativo = pd.concat([historico_ativo, df_rent_final], ignore_index=True)
            
            # Ordenar por data e por tipo (Classe_Estrategia deve vir depois de Historico para ser o 'last')
            # 'Historico' (H) < 'Classe_Estrategia' (C)? Não, C < H.
            # Então ascending=False faz: 'Historico', then 'Classe_Estrategia'.
            historico_ativo = historico_ativo.sort_values(
                ['data_referencia', 'data_processamento', 'Tipo_Registro'], 
                ascending=[True, True, False]
            )
            
            # Blindagem contra duplicidade: (Ativo, data_referencia)
            historico_ativo = historico_ativo.drop_duplicates(subset=['Ativo', 'data_referencia'], keep='last')
            
            # Ordenação cronológica para métricas futuras
            historico_ativo = historico_ativo.sort_values('data_referencia')
            historico_ativo.to_csv(historico_ativo_path, index=False)
            print(f"INFO: Histórico de ativo atualizado com blindagem (Ref: {data_referencia})")
            
    except Exception as e:
        logger.error(f"Erro ao atualizar histórico: {e}", exc_info=True)
        raise



def _tentar_split_tabela(df):
    """Auxiliar para splitar tabelas coladas."""
    if df is None or df.empty:
        return df
        
    # Se tiver poucas colunas, tentar split agressivo em todas as linhas (incluindo header se for tratado como linha)
    if len(df.columns) < 4:
        new_rows = []
        # Incluir o header como a primeira "linha" para ser splitado também
        header_as_row = "  ".join([str(c) for c in df.columns])
        all_lines = [header_as_row] + ["  ".join([str(x) for x in row if pd.notna(x)]) for _, row in df.iterrows()]
        
        for line_text in all_lines:
            # Regex que aceita split em 1 espaço se for em pontos de transição 
            parts = re.split(r'\s{2,}|(?<=[a-zA-Z\d])\s(?=R\$)|(?<=\d{2}/\d{2}/\d{4})\s', line_text)
            parts = [p.strip() for p in parts if p.strip()]
            if len(parts) >= 2:
                new_rows.append(parts)
        
        if len(new_rows) > 0:
            df_temp = pd.DataFrame(new_rows)
            # Tentar usar a primeira linha como header
            first_row_str = " ".join([str(x) for x in df_temp.iloc[0]]).lower()
            if any(k in first_row_str for k in ['ativo', 'valor', 'saldo', 'quantidade', 'ms', 'mes', 'variacao']):
                df_temp.columns = df_temp.iloc[0]
                df_temp = df_temp.iloc[1:].reset_index(drop=True)
            return df_temp
    return df

def _normalizar_tabela_composicao(df):
    """Identifica e normaliza a tabela de composição de carteira."""
    if df is None or df.empty: return None
    
    # Split agressivo
    df = _tentar_split_tabela(df)
    if df is None or not hasattr(df, 'columns') or len(df.columns) < 2: return None
    
    mapping = {
        'ativo': 'Ativo', 'produto': 'Ativo', 'descrição': 'Ativo',
        'quantidade': 'Quantidade', 'qtde': 'Quantidade',
        'valor': 'Valor', 'financeiro': 'Valor', 'saldo': 'Valor',
        'alocação': 'Alocacao_Porc', 'aloc': 'Alocacao_Porc', '%': 'Alocacao_Porc'
    }
    
    # Identificação por keywords
    header_str = " ".join([str(c) for c in df.columns]).lower()
    data_str = " ".join([str(v) for v in df.iloc[0].values]).lower() if len(df) > 0 else ""
    full_text = header_str + " " + data_str
    matches = sum(1 for k in mapping.keys() if k in full_text)
    
    # Identificação por keywords
    header_str = " ".join([str(c) for c in df.columns]).lower()
    data_str = " ".join([str(v) for v in df.iloc[0].values]).lower() if len(df) > 0 else ""
    full_text = header_str + " " + data_str
    matches = sum(1 for k in mapping.keys() if k in full_text)
    
    new_cols = {}
    for col in df.columns:
        c_lower = str(col).lower().replace(" ", "")
        for k, v in mapping.items():
            if k in c_lower:
                new_cols[col] = v
                break
                
    # Fallback posicional
    if (not new_cols or len(new_cols) < 2) and matches >= 2:
        for col in df.columns:
            sample = str(df[col].iloc[0]) if len(df) > 0 else ""
            if 'R$' in sample: new_cols[col] = 'Valor'
            # Porcentagem
            elif '%' in sample: new_cols[col] = 'Alocacao_Porc'
            # Ativo
            elif len(sample) > 4:
                if 'Ativo' not in new_cols.values(): new_cols[col] = 'Ativo'

    if not new_cols: return None
        
    res = df.rename(columns=new_cols)
    # Manter APENAS as colunas mapeadas
    keep = [c for c in res.columns if c in mapping.values()]
    if not keep: return None
    
    res = res[keep].copy()
    res = res.loc[:, ~res.columns.duplicated()]
    
    # Limpeza básica em Ativo
    if 'Ativo' in res.columns:
        res['Ativo'] = res['Ativo'].astype(str)
        res = res[res['Ativo'].str.len() < 100] # Limite mais relaxado
    
    res = res.dropna(subset=[c for c in res.columns if c != 'data_processamento'], how='all')
    return res if len(res) > 0 else None

def _normalizar_tabela_rentabilidade(df):
    """Identifica e normaliza a tabela de rentabilidade por ativo."""
    if df is None or df.empty: return None
    
    df = _tentar_split_tabela(df)
    if df is None or len(df.columns) < 2: return None
    
    mapping = {
        'ativo': 'Ativo', 'produto': 'Ativo', 'mês': 'Mes', 'mes': 'Mes',
        'variação': 'Variacao_Porc', 'variacao': 'Variacao_Porc', 'rentabilidade': 'Variacao_Porc',
        'variacao_porc': 'Variacao_Porc', 'benchmark': 'Benchmark'
    }
    
    # Identificação por keywords
    header_str = " ".join([str(c) for c in df.columns]).lower()
    data_str = " ".join([str(v) for v in df.iloc[0].values]).lower() if len(df) > 0 else ""
    full_text = header_str + " " + data_str
    matches = sum(1 for k in mapping.keys() if k in full_text)
    
    new_cols = {}
    for col in df.columns:
        c_lower = str(col).lower().replace(" ", "")
        for k, v in mapping.items():
            if k in c_lower:
                new_cols[col] = v
                break
                
    # Fallback posicional para rentabilidade
    if (not new_cols or len(new_cols) < 2) and matches >= 2:
        for col in df.columns:
            sample = str(df[col].iloc[0]) if len(df) > 0 else ""
            # Porcentagem
            if '%' in sample:
                if 'Variacao_Porc' not in new_cols.values(): new_cols[col] = 'Variacao_Porc'
            # Data
            elif re.search(r'\d{1,2}/\d{1,2}/\d{2,4}', sample) or any(m in sample.lower() for m in ['jan','fev','mar','abr','mai','jun','jul','ago','set','out','nov','dez']):
                if 'Mes' not in new_cols.values(): new_cols[col] = 'Mes'
            # Ativo
            elif len(sample) > 4:
                if 'Ativo' not in new_cols.values(): new_cols[col] = 'Ativo'

    # Se mapeou algo, retornar
    if not new_cols: return None
        
    res = df.rename(columns=new_cols)
    # Manter APENAS as colunas mapeadas (que agora têm nomes amigáveis)
    keep = [c for c in res.columns if c in mapping.values()]
    if not keep: return None
    
    res = res[keep].copy()
    res = res.loc[:, ~res.columns.duplicated()]
    return res if len(res) > 0 else None    


