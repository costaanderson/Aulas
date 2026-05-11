import pandas as pd
import sys
import os

# Adicionar o diretório ao path para importar o processador
sys.path.insert(0, os.getcwd())

from processing.consolidado import _normalizar_tabela_composicao, _normalizar_tabela_rentabilidade

def test_on_debug_data():
    debug_dir = 'debug_output'
    if not os.path.exists(debug_dir):
        print(f"Diretório {debug_dir} não encontrado.")
        return

    raw_files = [f for f in os.listdir(debug_dir) if f.endswith('_raw.csv')]
    print(f"Testando em {len(raw_files)} arquivos brutos...")

    found_comp = 0
    found_rent = 0

    for f in raw_files:
        path = os.path.join(debug_dir, f)
        df = pd.read_csv(path)
        
        comp = _normalizar_tabela_composicao(df)
        rent = _normalizar_tabela_rentabilidade(df)
        
        if comp is not None:
            found_comp += 1
            print(f"[COMP] {f} -> {comp.columns.tolist()} ({len(comp)} linhas)")
        if rent is not None:
            found_rent += 1
            print(f"[RENT] {f} -> {rent.columns.tolist()} ({len(rent)} linhas)")

    print("-" * 30)
    print(f"Total Composicao: {found_comp}")
    print(f"Total Rentabilidade: {found_rent}")

if __name__ == "__main__":
    test_on_debug_data()
