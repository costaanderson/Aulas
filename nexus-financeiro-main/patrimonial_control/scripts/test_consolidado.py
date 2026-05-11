import pandas as pd
import os
import sys

# Mocking _limpar_nome_categoria
def _limpar_nome_categoria(s):
    return str(s).strip()

def test_consolidado_logic():
    # Simular df_estrategico
    df_strat = pd.DataFrame([
        {'Ativo': 'Inflação', 'Variacao_Porc': -0.84, 'Tipo_Registro': 'Classe_Estrategia'},
        {'Ativo': 'Pós Fixado', 'Variacao_Porc': 0.18, 'Tipo_Registro': 'Classe_Estrategia'}
    ])
    
    # Simular historico_ativo
    historico_ativo = pd.DataFrame([
        {'Ativo': 'Inflação', 'Variacao_Porc': 0.0, 'data_referencia': '2026-03', 'data_processamento': '2026-03-18 00:04:32', 'Tipo_Registro': 'Historico'},
        {'Ativo': 'Pós Fixado', 'Variacao_Porc': 0.15, 'data_referencia': '2026-03', 'data_processamento': '2026-03-18 00:04:32', 'Tipo_Registro': 'Historico'}
    ])
    
    data_referencia = '2026-03'
    data_processamento = '2026-03-18 00:50:00'
    
    # Lógica do consolidado.py (simplificada)
    df_rent_final = df_strat.copy()
    df_rent_final['data_referencia'] = data_referencia
    df_rent_final['data_processamento'] = data_processamento
    
    # Normalizar nomes
    df_rent_final['Ativo'] = df_rent_final['Ativo'].apply(lambda x: _limpar_nome_categoria(str(x)))
    historico_ativo['Ativo'] = historico_ativo['Ativo'].apply(lambda x: _limpar_nome_categoria(str(x)))
    
    if 'Tipo_Registro' not in historico_ativo.columns:
        historico_ativo['Tipo_Registro'] = 'Historico'
    
    print("BEFORE CONCAT:")
    print(historico_ativo)
    print(df_rent_final)
    
    combined = pd.concat([historico_ativo, df_rent_final], ignore_index=True)
    
    # Ordenar
    combined = combined.sort_values(
        ['data_referencia', 'data_processamento', 'Tipo_Registro'], 
        ascending=[True, True, True]
    )
    
    print("SORTED:")
    print(combined)
    
    # Drop duplicates
    final = combined.drop_duplicates(subset=['Ativo', 'data_referencia'], keep='last')
    
    print("FINAL:")
    print(final)

if __name__ == "__main__":
    test_consolidado_logic()
