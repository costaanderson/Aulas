
import os
import sys
import pandas as pd
import logging

# Adicionar o diretório raiz ao sys.path para importações funcionarem
sys.path.insert(0, r"c:\Users\User\Desktop\Pastas_pessoais\Anderson\Projetos_Python\Nexus Financeiro\patrimonial_control")

from data_sources.xperformance_parser import XPerformanceParser

def test_strategic_extraction():
    logging.basicConfig(level=logging.INFO)
    pdf_path = r"c:\Users\User\Desktop\Pastas_pessoais\Anderson\Projetos_Python\Nexus Financeiro\sandbox\debug_XPerformance - 2026-01.pdf"
    
    parser = XPerformanceParser()
    df = parser._extract_composition_strategy(pdf_path)
    
    print("\n--- TEST RESULTS ---")
    if df.empty:
        print("FAIL: No strategic classes extracted.")
    else:
        print(f"SUCCESS: Extracted {len(df)} classes.")
        print("\nClasses found:")
        pd.set_option('display.max_rows', None)
        print(df[['Ativo', 'Alocacao_Porc', 'Valor', 'Variacao_Porc']])
        df.to_csv(r"c:\Users\User\Desktop\Pastas_pessoais\Anderson\Projetos_Python\Nexus Financeiro\patrimonial_control\storage\test_results.csv", index=False)
        
        # Validation
        total_weight = df['Alocacao_Porc'].sum()
        total_value = df['Valor'].sum()
        print(f"\nTotal Weight: {total_weight:.2f}%")
        print(f"Total Value: R$ {total_value:,.2f}")
        
        if len(df) >= 6:
            print("PASS: Found 6 or more strategic classes.")
        else:
            print(f"WARNING: Only found {len(df)} classes. Expected at least 6.")

if __name__ == "__main__":
    test_strategic_extraction()
