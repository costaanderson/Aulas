import re
import pandas as pd
import sys
import os

# Adicionar path para importar do projeto
sys.path.insert(0, os.getcwd())

import logging
logging.basicConfig(level=logging.INFO)

def flexible_pattern(word):
    return r'\s*'.join([re.escape(c) for c in word])

def test_extraction_v2():
    txt_path = "storage/march_2026_text.txt"
    with open(txt_path, "r", encoding="utf-8") as f:
        full_text = f.read()
    
    # Normalização agressiva
    full_text = re.sub(r'[ \t]+', ' ', full_text)
    
    print(f"DEBUG: Tamanho do texto: {len(full_text)}")
    
    # 1. Localizar Seção
    marker_re = flexible_pattern("ESTRATÉGIA") + r'\s*:\s*' + flexible_pattern("COMPOSIÇÃO")
    marker_match = re.search(marker_re, full_text, re.IGNORECASE)
    
    if not marker_match:
        print("FAIL: Marker não encontrado (Flexible)")
        return
        
    print(f"SUCCESS: Marker encontrado na posição {marker_match.start()}")
    start_idx = marker_match.end()
    
    end_re = flexible_pattern("HISTÓRICO") + r'|' + flexible_pattern("PERFORMANCE") + r'|' + flexible_pattern("RENTABILIDADE")
    end_match = re.search(end_re, full_text[start_idx:], re.IGNORECASE)
    raw_section = full_text[start_idx:start_idx + end_match.start()] if end_match else full_text[start_idx:start_idx+3000]
    
    print(f"DEBUG: Tamanho da seção: {len(raw_section)}")
    
    # 2. Extração Sequencial
    # Nomes + Pesos
    names_with_weights = re.findall(r'([A-ZÀ-Úa-zà-ú0-9\s\.ﬂ]{3,40})\s*\(\s*([-+]?[\d,.]+)\s*%\s*\)', raw_section)
    print(f"DEBUG: Nomes/Pesos encontrados: {len(names_with_weights)}")
    for i, (n, w) in enumerate(names_with_weights):
        print(f"  {i}: {n.strip()} -> {w}%")
        
    # Saldos
    balances = re.findall(r'(-?\s*R\$\s*[\d\.,]{4,20})', raw_section)
    if not balances:
        balances = re.findall(r'(?:\n|\s)(-?[\d\.]{1,12},\d{2})(?:\n|\s)', raw_section)
    print(f"DEBUG: Saldos encontrados: {len(balances)}")
    for i, b in enumerate(balances[:10]):
        print(f"  {i}: {b}")
        
    # Retornos
    returns = re.findall(r'(?:\n|\s|[(])([-+]?[\d,.]+)%(?:\s|\n|[)])', raw_section)
    # Filtrar pesos
    returns = [r for r in returns if r not in [nw[1] for nw in names_with_weights]]
    print(f"DEBUG: Retornos encontrados: {len(returns)}")
    for i, r in enumerate(returns[:10]):
        print(f"  {i}: {r}%")

    # 3. Fallback Benchmarks
    bench_re = flexible_pattern("RENTABILIDADE MENSAL")
    bench_match = re.search(bench_re + r'\s*([\s\d,%+-]+)', full_text, re.IGNORECASE)
    if bench_match:
        print("SUCCESS: Rentabilidade Mensal (Benchmark) encontrada")
        percents = re.findall(r'([-+]?[\d,]+)\s*%', bench_match.group(1))
        print(f"DEBUG: Percentuais em Rentabilidade: {len(percents)}")
        print(f"  Matches: {percents}")
    else:
        print("FAIL: Rentabilidade Mensal NÃO encontrada")

if __name__ == "__main__":
    test_extraction_v2()
