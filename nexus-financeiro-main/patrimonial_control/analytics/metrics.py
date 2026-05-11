import pandas as pd
import numpy as np
import re
import warnings

def _limpar_nome_categoria(nome):
    """
    Remove ruídos de extração de nomes de categorias/classes.
    Ex: '99,96% Pré Fixado' -> 'Pré Fixado'
    """
    if pd.isna(nome): return ""
    s = str(nome).strip()
    
    # 1. Remover percentuais no início (ex: '99,96% ', '100,00% ')
    s = re.sub(r'^\d+([,.]\d+)?%\s*', '', s)
    
    # 2. Remover percentuais no fim (ex: ' Pós Fixado 30,21%')
    s = re.sub(r'\s*\d+([,.]\d+)?%\s*$', '', s)
    
    # 3. Remover 'R$ ...' se houver
    s = re.sub(r'^R\$\s*', '', s)
    
    # 4. Normalização de espaços
    s = re.sub(r'\s+', ' ', s)
    
    return s.strip()

# Lista de termos que indicam ruído ou tabelas de sumário do PDF
RUIDO_LABELS = [
    "CDI", "IPCA", "IBOV", "Volatilidade", "Mínimo", "Máximo", 
    "BENCHMARKS", "RENTABILIDADE", "Meses", "Acima do", "Abaixo do",
    "Índice", "Benchmark", "Classes"
]

def is_ativo_real(nome):
    """
    Verifica se o nome do ativo parece ser um ativo/fundo real 
    ou apenas um rótulo de sumário do PDF.
    """
    if pd.isna(nome): return False
    nome_upper = str(nome).upper()
    
    # 1. Verificar lista de ruído
    for label in RUIDO_LABELS:
        if label.upper() in nome_upper:
            return False
            
    # 2. Heurística de tamanho e ruído de tabela
    if len(nome_upper) > 130 and " " in nome_upper:
        return False
        
    # Se contiver muitos R$ ou % (indicando linha de tabela inteira capiturada como Ativo)
    if nome_upper.count("R$") > 1 or nome_upper.count("%") > 2:
        return False
        
    # 4. Caso positivo específico: Classes Estratégicas conhecidas
    CLASSES_OK = [
        "PÓS FIXADO", "INFLAÇÃO", "PRÉ FIXADO", "RENDA VARIÁVEL BRASIL", 
        "FUNDOS LISTADOS", "ALTERNATIVO", "CAIXA", "PROVENTOS", 
        "MULTIMERCADO", "INTERNACIONAL", "RENDA FIXA GLOBAL"
    ]
    if any(c in nome_upper for c in CLASSES_OK):
        return True
        
    return True # Se não for ruído óbvio e tiver letras, assumimos que é real

def _extrair_valor_da_string(s, multi=False):
    """
    Extrai valores numéricos de uma string suja com contexto (% ou R$).
    Suporta formatos brasileiros (1.234,56) e americanos/internos (1234.56).
    """
    if pd.isna(s) or s == "" or s == "-": return [] if multi else np.nan
    s = str(s).replace('\xa0', ' ').replace('\u200b', '').strip()
    
    # 1. Tentar capturar números com seus contextos (R$, %)
    # Padrão flexível: opcional R$, número com . ou , opcional %
    matches = re.finditer(r'(R\$)?\s*([-+]?\d+[\d\.,]*)\s*(%?)', s)
    
    vals = []
    for m in matches:
        num_str = m.group(2)
        is_perc = m.group(3) == '%'
        
        # Heurística de limpeza de número:
        # Se houver , e ., assumimos padrão BR (1.234,56)
        if ',' in num_str and '.' in num_str:
            num_str = num_str.replace('.', '').replace(',', '.')
        # Se houver apenas ,, tratamos como decimal (formatos PDF comuns 0,39)
        elif ',' in num_str:
            num_str = num_str.replace(',', '.')
        # Se houver apenas ., e não for separador de milhares óbvio (ex: 1.234)
        # mas no Brasil usamos . para milhares. No entanto, se o número for lido de CSV, 
        # ele já estará como 1234.56. 
        # Vamos assumir que . é decimal se estiver no final (ex: .56) ou se não houver mais nada.
        
        try:
            val = float(num_str)
            if is_perc:
                vals.append(val / 100.0)
            else:
                vals.append(val)
        except:
            continue
            
    if multi:
        return vals
    return vals[0] if vals else np.nan

def _extrair_financeiro(s):
    """
    Tenta capturar o valor que estava associado a R$ ou o primeiro valor grande.
    """
    if pd.isna(s) or s == "": return np.nan
    s = str(s).replace('\xa0', ' ')
    
    match = re.search(r'R\$\s*([-+]?\d+(?:\.\d{3})*(?:,\d+)?)', s)
    if match:
        num_str = match.group(1).replace('.', '').replace(',', '.')
        try: return float(num_str)
        except: pass
        
    vals = _extrair_valor_da_string(s, multi=True)
    # Se não achar R$, pega o maior valor (geralmente saldo/patrimônio)
    return max(vals) if vals else np.nan

def preparar_serie_temporal(df):
    """
    Garante que data_referencia seja datetime e ordena o DataFrame.
    """
    if df is None or df.empty:
        return pd.DataFrame()
        
    if 'data_referencia' not in df.columns:
        return pd.DataFrame()
        
    df_copy = df.copy()
    df_copy = df_copy.dropna(subset=['data_referencia'])
    
    # Filtrar nomes de ativos reais
    if 'Ativo' in df_copy.columns:
        df_copy = df_copy[df_copy['Ativo'].apply(is_ativo_real)]
        
    df_copy['data_referencia'] = pd.to_datetime(df_copy['data_referencia'], errors='coerce')
    df_copy = df_copy.dropna(subset=['data_referencia'])
    df_copy = df_copy.sort_values('data_referencia').reset_index(drop=True)
    
    return df_copy

def calcular_contribuicao_por_classe_extraida(df_classe, df_ativo=None):
    """
    Atribui performance por classe com filtragem de ruído e mapeamento posicional.
    """
    if df_classe is None or df_classe.empty:
        return pd.DataFrame()
        
    df_c = df_classe.copy()
    df_c = df_c[df_c['Ativo'].apply(is_ativo_real)]
    
    def extract_metrics(row):
        val_str = str(row.get('Alocacao_Porc', ''))
        
        # Encontrar valores com contexto
        matches = list(re.finditer(r'(R\$)?\s*([-+]?\d+(?:\.\d{3})*(?:,\d+)?)\s*(%?)', val_str))
        
        r_val = np.nan
        vals_perc = []
        
        for m in matches:
            has_rs = m.group(1) is not None
            num_str = m.group(2).replace('.', '').replace(',', '.')
            is_perc = m.group(3) == '%'
            try:
                val = float(num_str)
                if has_rs:
                    r_val = val
                elif is_perc:
                    vals_perc.append(val / 100)
                elif val > 100 and pd.isna(r_val):
                    # Se for um valor grande sem %, tratamos como financeiro
                    r_val = val
            except:
                continue
        
        # Mapeamento XP Performance:
        # 1º % -> Peso/Alocação
        # 2º % -> Rentabilidade Mensal
        p_val = vals_perc[0] if len(vals_perc) >= 1 else np.nan
        ret_val = vals_perc[1] if len(vals_perc) >= 2 else np.nan
        
        # Caso especial: se Variacao_Porc estiver preenchido, ele manda
        ret_direct = _extrair_valor_da_string(row.get('Variacao_Porc', ''))
        if not pd.isna(ret_direct):
            ret_val = ret_direct
            
        return pd.Series([r_val, p_val, ret_val])

    df_c[['Valor_RS', 'Peso_Aloc', 'Retorno_Classe']] = df_c.apply(extract_metrics, axis=1)
    df_c = df_c.dropna(subset=['data_referencia'])
    
    def calc_profit(row):
        r = row['Retorno_Classe']
        v = row['Valor_RS']
        if pd.isna(r) or pd.isna(v) or r <= -1: return 0
        # V = Cap_Ant * (1+r) -> Cap_Ant = V / (1+r)
        cap_ant = v / (1 + r)
        return v - cap_ant

    df_c['Lucro_RS'] = df_c.apply(calc_profit, axis=1)
    df_c['Contribuicao_Total'] = df_c['Peso_Aloc'] * df_c['Retorno_Classe']
    
    return df_c

def calcular_retorno_mensal_carteira(df, coluna_valor='Valor'):
    """
    Calcula o retorno percentual mensal da carteira.

    Lógica:
        1. Agrega o valor total da carteira por data_referencia
        2. Ordena cronologicamente
        3. Calcula: retorno = (valor_atual - valor_anterior) / valor_anterior

    Args:
        df: DataFrame com colunas 'data_referencia' e coluna_valor
        coluna_valor: Nome da coluna com valores financeiros (padrão: 'Valor')

    Returns:
        DataFrame com colunas: data_referencia, valor_total, retorno_mensal
    """
    if df is None or df.empty:
        return pd.DataFrame(columns=['data_referencia', 'valor_total', 'retorno_mensal'])

    df_work = df.copy()

    # 1. Garantir que data_referencia e valor sejam utilizáveis
    if 'data_referencia' not in df_work.columns or coluna_valor not in df_work.columns:
        return pd.DataFrame(columns=['data_referencia', 'valor_total', 'retorno_mensal'])

    df_work[coluna_valor] = pd.to_numeric(df_work[coluna_valor], errors='coerce')
    df_work = df_work.dropna(subset=['data_referencia', coluna_valor])

    if df_work.empty:
        return pd.DataFrame(columns=['data_referencia', 'valor_total', 'retorno_mensal'])

    # 2. Agregar valor total da carteira por data
    df_agg = (
        df_work
        .groupby('data_referencia')[coluna_valor]
        .sum()
        .reset_index()
        .rename(columns={coluna_valor: 'valor_total'})
    )

    # 3. Ordenar cronologicamente
    df_agg['data_referencia'] = pd.to_datetime(df_agg['data_referencia'], errors='coerce')
    df_agg = df_agg.dropna(subset=['data_referencia'])
    df_agg = df_agg.sort_values('data_referencia').reset_index(drop=True)

    # 4. Calcular retorno mensal: (atual - anterior) / anterior
    df_agg['retorno_mensal'] = df_agg['valor_total'].pct_change()

    # 5. Tratar edge case: divisão por zero (valor_anterior == 0)
    mask_zero_prev = df_agg['valor_total'].shift(1) == 0
    df_agg.loc[mask_zero_prev, 'retorno_mensal'] = np.nan

    return df_agg[['data_referencia', 'valor_total', 'retorno_mensal']]

def calcular_retorno_acumulado(df, coluna_valor):
    """
    Retorno acumulado filtrando ruídos.
    """
    df_prep = preparar_serie_temporal(df)
    if df_prep.empty: return pd.DataFrame()
    
    def smart_val(row):
        v = _extrair_valor_da_string(row[coluna_valor])
        if pd.isna(v): v = _extrair_valor_da_string(row['Ativo'])
        return v

    df_prep['Val_Clean'] = df_prep.apply(smart_val, axis=1)
    df_prep = df_prep.dropna(subset=['Val_Clean'])
    
    df_prep['Retorno_Acumulado'] = df_prep.groupby('Ativo')['Val_Clean'].transform(
        lambda x: (1 + x).cumprod() - 1
    )
    
    return df_prep[['Ativo', 'data_referencia', 'Retorno_Acumulado']]

def calcular_crescimento_percentual(df, coluna_valor):
    """
    Cálculo de crescimento entre períodos.
    """
    df_prep = preparar_serie_temporal(df)
    if df_prep.empty: return pd.DataFrame()
    
    df_prep[coluna_valor] = pd.to_numeric(df_prep[coluna_valor], errors='coerce')
    df_prep = df_prep.dropna(subset=[coluna_valor])
    
    df_prep['Crescimento_Percentual'] = df_prep.groupby('Ativo')[coluna_valor].transform(
        lambda x: x.pct_change()
    )
    
    return df_prep[['Ativo', 'data_referencia', 'Crescimento_Percentual']]

def calcular_contribuicao_estrategica(df_modelo):
    """
    Calcula contribuição e lucro de forma determinística baseada no Modelo de Carteira.
    
    Entrada esperada (colunas):
        - Classe
        - Peso (decimal ou percentual, será normalizado)
        - Valor (Saldo Bruto em R$)
        - Retorno (decimal ou percentual, será normalizado)
        - data_referencia
        
    Saída:
        DataFrame agregado por Classe com:
        - Peso (decimal)
        - Retorno (decimal)
        - Contribuicao (decimal)
        - Lucro_RS (float)
    """
    if df_modelo is None or df_modelo.empty:
        return pd.DataFrame()
        
    df = df_modelo.copy()
    
    # Validação Básica de Colunas
    cols_req = ['Classe', 'Peso', 'Valor', 'Retorno']
    for c in cols_req:
        if c not in df.columns:
            # Tentar recuperar Valor se não existir (compatibilidade com versões anteriores)
            if c == 'Valor':
                df['Valor'] = 0.0
            else:
                return pd.DataFrame()

    # 1. Normalização de Tipos
    # Assumimos escala decimal (0.01 = 1%) vinda do Modelo de Carteira
    df['Peso'] = pd.to_numeric(df['Peso'], errors='coerce').fillna(0.0)
    df['Retorno'] = pd.to_numeric(df['Retorno'], errors='coerce').fillna(0.0)
    df['Valor'] = pd.to_numeric(df['Valor'], errors='coerce').fillna(0.0)
    
    # 2. Cálculo Matemático (Linha a Linha)
    # Contribuição = Peso * Retorno
    # Lucro = Valor * Retorno
    df['Contrib_Individual'] = df['Peso'] * df['Retorno']
    df['Lucro_Individual'] = df['Valor'] * df['Retorno']
    
    # 3. Agregação por Classe
    grouped = df.groupby('Classe').agg({
        'Peso': 'sum',
        'Valor': 'sum',
        'Contrib_Individual': 'sum',
        'Lucro_Individual': 'sum'
    }).reset_index()
    
    # Renomear para saída padrão
    grouped = grouped.rename(columns={
        'Contrib_Individual': 'Contribuicao',
        'Lucro_Individual': 'Lucro_RS'
    })
    
    # 4. Recálculo do Retorno da Classe (Ponderado)
    # Retorno_Classe = Contribuição_Classe / Peso_Classe
    # Evitar divisão por zero
    grouped['Retorno'] = grouped.apply(
        lambda row: row['Contribuicao'] / row['Peso'] if abs(row['Peso']) > 0.0001 else 0.0, 
        axis=1
    )
    
    # 5. Ordenação e Seleção Final
    grouped = grouped.sort_values('Peso', ascending=False)
    
    return grouped[['Classe', 'Peso', 'Retorno', 'Contribuicao', 'Lucro_RS']]

def validar_fechamento_contribuicao(df_resultado, retorno_total_carteira):
    """
    Valida se a soma das contribuições fecha com o retorno total informado.
    Threshold de precisão: 0.0001
    """
    if df_resultado.empty:
        return 0.0

    soma_contribuicoes = df_resultado['Contribuicao'].sum()
    diferenca_absoluta = abs(soma_contribuicoes - retorno_total_carteira)

    if diferenca_absoluta > 0.0001:
        warnings.warn(
            f"ALERTA MATEMÁTICO: Descasque detectado no fechamento. "
            f"Soma Contrib ({(soma_contribuicoes):.6f}) != Retorno Total ({retorno_total_carteira:.6f}). "
            f"Dif: {diferenca_absoluta:.6f}"
        )

    return diferenca_absoluta
