import pdfplumber
import os
import sys
import pandas as pd

# Adicionar diretório ao path
sys.path.insert(0, os.getcwd())
from config import settings
from processing.debug_utils import salvar_debug

def find_composition_table():
    temp_dir = settings.STORAGE['temp_directory']
    pdf_files = [f for f in os.listdir(temp_dir) if f.endswith('.pdf')]
    if not pdf_files:
        print("Nenhum PDF no temp.")
        return
    
    pdf_path = os.path.join(temp_dir, pdf_files[0])
    print(f"Inspecionando {pdf_path} com pdfplumber...")
    
    with pdfplumber.open(pdf_path) as pdf:
        for i, page in enumerate(pdf.pages):
            text = page.extract_text()
            if text and ("POSIÇÃO" in text.upper() or "COMPOSIÇÃO" in text.upper() or "DETALHADA" in text.upper()):
                print(f"Página {i+1} parece conter dados de composição.")
                tables = page.extract_tables()
                print(f"Encontradas {len(tables)} tabelas na página {i+1}.")
                for j, table in enumerate(tables):
                    df = pd.DataFrame(table)
                    print(f"\n--- Tabela {j+1} ---")
                    print(df.head(5))
                    salvar_debug(df, f"debug_pdfplumber_p{i+1}_t{j+1}.csv", categoria="raw")

if __name__ == "__main__":
    find_composition_table()
