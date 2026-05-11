import os
import sys
import pandas as pd
import logging

# Adicionar diretório ao path
sys.path.insert(0, os.getcwd())

from config import settings
from data_sources.drive_reader import DriveReader
from data_sources.xperformance_parser import XPerformanceParser

def compare_tools():
    logging.basicConfig(level=logging.INFO)
    
    # 1. Autenticar e baixar
    drive_reader = DriveReader(
        client_secrets_file=settings.GOOGLE_DRIVE['client_secrets_file'],
        credentials_file=settings.GOOGLE_DRIVE['credentials_file'],
        folder_id=settings.GOOGLE_DRIVE['xperformance_folder_id']
    )
    drive_reader.authenticate()
    file_info = drive_reader.get_most_recent_file()
    temp_path = os.path.join(settings.STORAGE['temp_directory'], "test_" + file_info['title'])
    drive_reader.download_file(file_info, temp_path)
    
    parser = XPerformanceParser()
    
    results = {}
    
    for tool in ['tabula', 'camelot', 'pdfplumber']:
        print(f"\n--- Testando {tool} ---")
        try:
            if tool == 'tabula':
                dfs = parser._extract_with_tabula(temp_path)
            elif tool == 'camelot':
                dfs = parser._extract_with_camelot(temp_path)
            elif tool == 'pdfplumber':
                dfs = parser._extract_with_pdfplumber(temp_path)
            
            print(f"Encontrou {len(dfs)} tabelas úteis.")
            for i, df in enumerate(dfs[:3]): # Primeiras 3
                print(f"Tabela {i+1} shape: {df.shape}")
                print(df.columns.tolist())
        except Exception as e:
            print(f"Erro com {tool}: {e}")

if __name__ == "__main__":
    compare_tools()
