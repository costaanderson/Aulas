import re
import pandas as pd
import sys
import os

# Adicionar path para importar do projeto
sys.path.insert(0, os.getcwd())

from data_sources.xperformance_parser import XPerformanceParser
import logging

logging.basicConfig(level=logging.INFO)

def test_extraction():
    # Caminho do arquivo de texto extraído que já temos
    txt_path = "storage/march_2026_text.txt"
    with open(txt_path, "r", encoding="utf-8") as f:
        full_text = f.read()
    
    print(f"DEBUG: Tamanho do texto: {len(full_text)}")
    
    # Simular o comportamento do parser
    marker_pattern = re.compile(r'E\s*S\s*T\s*R\s*A\s*T\s*[ÉE]\s*G\s*I\s*A\s*:\s*C\s*O\s*M\s*P\s*O\s*S\s*I\s*[ÇC]\s*[ÃA]\s*O', re.IGNORECASE)
    marker_match = marker_pattern.search(full_text)
    
    if not marker_match:
        print("FAIL: Marker não encontrado (Macro)")
        # Fallback 1
        marker_match = re.search(r'C\s*O\s*M\s*P\s*O\s*S\s*I\s*[ÇC]\s*[ÃA]\s*O', full_text, re.IGNORECASE)
    
    if marker_match:
        print(f"SUCCESS: Marker encontrado na posição {marker_match.start()}")
        print(f"DEBUG: Contexto: {full_text[marker_match.start():marker_match.end()+20]}")
        
        text_from_marker = full_text[marker_match.end():]
        end_match = re.search(r'ESTRAT[ÉE]GIA\s*:\s*PERFORMANCE|RENTABILIDADE', text_from_marker, re.IGNORECASE)
        
        # O end_match também pode estar espaçado!
        if not end_match:
            end_match = re.search(r'E\s*S\s*T\s*R\s*A\s*T\s*[ÉE]\s*G\s*I\s*A\s*:\s*P\s*E\s*R\s*F\s*O\s*R\s*M\s*A\s*N\s*C\s*E', text_from_marker, re.IGNORECASE)
        
        raw_section = text_from_marker[:end_match.start()] if end_match else text_from_marker[:2000]
        print(f"DEBUG: Tamanho da seção: {len(raw_section)}")
        
        # Testar Regex de Nomes e Pesos
        names_weights = re.findall(r'([A-ZÀ-Úa-zà-ú0-9\s\.ﬂ]{3,50})\s*\(\s*([-+]?[\d,]+)%\)', raw_section)
        print(f"DEBUG: Nomes/Pesos encontrados: {len(names_weights)}")
        for i, (n, w) in enumerate(names_weights[:5]):
            print(f"  {i}: {n} -> {w}%")
            
        # Testar Regex de Saldos
        balances_raw = re.findall(r'(-?\s*R\$\s*[\d\.,]{4,20}|-?\d{1,3}(?:\.\d{3}){1,}\d*,[\d]{2})', raw_section)
        print(f"DEBUG: Saldos encontrados: {len(balances_raw)}")
        for i, b in enumerate(balances_raw[:5]):
            print(f"  {i}: {b}")
            
        # Testar Regex de Retornos
        returns_raw = re.findall(r'(?:\n|\s)([-+]?[\d,]+%|(?:\s-\s|\s-\n))', raw_section)
        print(f"DEBUG: Retornos encontrados: {len(returns_raw)}")
        for i, r in enumerate(returns_raw[:5]):
            print(f"  {i}: {r}")

        # Testar Fallback Rentabilidade
        bench_match = re.search(r'RENTABILIDADE MENSAL\s*([\s\d,%+-]+)', full_text)
        if not bench_match:
             bench_match = re.search(r'R\s*E\s*N\s*T\s*A\s*B\s*I\s*L\s*I\s*D\s*A\s*D\s*E\s*M\s*E\s*N\s*S\s*A\s*L\s*([\s\d,%+-]+)', full_text, re.IGNORECASE)
        
        if bench_match:
            print("SUCCESS: Rentabilidade Mensal encontrada")
            all_percent_matches = re.findall(r'([-+]?[\d,]+)%', bench_match.group(1))
            print(f"DEBUG: Percentuais em Rentabilidade: {len(all_percent_matches)}")
            print(f"  Matches: {all_percent_matches}")
        else:
            print("FAIL: Rentabilidade Mensal NÃO encontrada")

if __name__ == "__main__":
    test_extraction()
