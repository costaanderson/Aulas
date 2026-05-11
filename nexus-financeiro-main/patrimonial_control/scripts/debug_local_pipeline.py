import os
import sys
import pandas as pd
import logging

# Adicionar diretório ao path
sys.path.insert(0, os.getcwd())

from config import settings
from data_sources.xperformance_parser import XPerformanceParser
from processing.consolidado import atualizar_historico

def debug_local():
    print("Iniciando depuração local (bypass Drive)...")
    
    # Configurar logging para ver o que acontece
    logging.basicConfig(level=logging.INFO)
    
    temp_dir = settings.STORAGE['temp_directory']
    pdf_files = [f for f in os.listdir(temp_dir) if f.endswith('.pdf')]
    
    if not pdf_files:
        print(f"Nenhum PDF encontrado em {temp_dir}")
        return
    
    pdf_path = os.path.join(temp_dir, pdf_files[0])
    print(f"Processando arquivo local: {pdf_path}")
    
    parser = XPerformanceParser()
    result = parser.parse(pdf_path)
    
    if result['success']:
        print(f"\nExtração concluída com {len(result['dataframes'])} fragmentos.")
        print("Chamando consolidado.atualizar_historico...\n")
        
        # Aqui os prints que adicionei no consolidado.py devem aparecer
        atualizar_historico(result['dataframes'])
        
        print("\nVerificando arquivos gerados...")
        for csv in ['historico_classe.csv', 'historico_ativo.csv']:
            path = os.path.join('storage', csv)
            if os.path.exists(path):
                df = pd.read_csv(path)
                print(f"- {csv}: {len(df)} linhas")
            else:
                print(f"- {csv}: NÃO ENCONTRADO")
    else:
        print("Erro no parser:", result['errors'])

if __name__ == "__main__":
    debug_local()
