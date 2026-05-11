"""
Configurações do sistema Patrimonial Control.
"""

import os

# Diretório base do projeto
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Google Drive
GOOGLE_DRIVE = {
    'client_secrets_file': os.path.join(BASE_DIR, 'client_secrets.json'),
    'credentials_file': os.path.join(BASE_DIR, 'mycreds.txt'),
    'xperformance_folder_id': '1qK8rjP3gQDvdchCdWwUfmPUjpYEKF7lc'
}

# Storage
STORAGE = {
    'directory': os.path.join(BASE_DIR, 'storage'),
    'ultimo_processado': os.path.join(BASE_DIR, 'storage', 'ultimo_processado.json'),
    'relatorio': os.path.join(BASE_DIR, 'storage', 'relatorio_executivo.txt'),
    'temp_directory': os.path.join(os.path.dirname(BASE_DIR), 'sandbox')
}

# Logging
LOGGING = {
    'level': 'INFO',  # DEBUG, INFO, WARNING, ERROR
    'format': '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    'date_format': '%Y-%m-%d %H:%M:%S'
}

# PDF Processing
PDF_PROCESSING = {
    'extraction_tools': ['tabula', 'camelot', 'pdfplumber'],
    'cleanup_temp_files': True
}

# Debug Mode
DEBUG = False
DEBUG_PATH = os.path.join(BASE_DIR, 'debug')

# Debug Directories
RAW_TABLES_DIR = os.path.join(DEBUG_PATH, 'raw_tables')
NORMALIZED_TABLES_DIR = os.path.join(DEBUG_PATH, 'normalized_tables')

# Asset Evaluation Thresholds
EVALUATION = {
    'min_dy_fii': 0.08,        # DY mínimo anual para FIIs (8%)
    'max_pvp_fii': 1.0,        # P/VP máximo aceitável para FIIs
    'min_liquidez_fii': 100000, # Liquidez diária mínima em R$
}

# Projection Settings
PROJECTION = {
    'meta_patrimonio': 500_000,   # Meta de patrimônio em R$
    'meta_renda_mensal': 4_000,   # Meta de renda passiva mensal em R$
    # 'aporte_mensal': 2000,      # Descomente para sobrescrever o cálculo automático
}
