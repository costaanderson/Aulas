"""
Agente de Ingestão — sem LLM.
Responsável por autenticar no Drive, detectar arquivo novo,
fazer dedup e baixar o PDF para processamento.
"""

import json
import logging
import os
from datetime import datetime
from typing import Optional

from config import settings
from data_sources.drive_reader import DriveReader


class AgenteIngestao:
    """Encapsula DriveReader com dedup via ultimo_processado.json."""

    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self.drive_reader = DriveReader(
            client_secrets_file=settings.GOOGLE_DRIVE['client_secrets_file'],
            credentials_file=settings.GOOGLE_DRIVE['credentials_file'],
            folder_id=settings.GOOGLE_DRIVE['xperformance_folder_id'],
        )

    def executar(self, force_reprocess: bool = False) -> Optional[dict]:
        """
        Autentica, busca o PDF mais recente e faz download.

        Returns:
            dict com 'pdf_path' e 'file_info', ou None se não há arquivo novo.
        """
        self.logger.info('[Ingestão] Autenticando no Google Drive...')
        self.drive_reader.authenticate()

        self.logger.info('[Ingestão] Buscando arquivo mais recente...')
        file_info = self.drive_reader.get_most_recent_file()

        if not file_info:
            self.logger.error('[Ingestão] Nenhum arquivo PDF encontrado no Drive.')
            return None

        # Dedup
        if not force_reprocess:
            ultimo = self._carregar_ultimo_processado()
            if ultimo.get('file_id') == file_info['id']:
                self.logger.info(
                    f"[Ingestão] Arquivo '{file_info['title']}' já processado. "
                    "Use --reprocess para forçar."
                )
                return None

        # Download
        os.makedirs(settings.STORAGE['temp_directory'], exist_ok=True)
        pdf_path = os.path.join(settings.STORAGE['temp_directory'], file_info['title'])

        self.logger.info(f"[Ingestão] Baixando '{file_info['title']}'...")
        if not self.drive_reader.download_file(file_info, pdf_path):
            self.logger.error('[Ingestão] Falha no download.')
            return None

        self.logger.info(f'[Ingestão] Download concluído: {pdf_path}')
        return {'pdf_path': pdf_path, 'file_info': file_info}

    def salvar_processado(self, file_info: dict):
        """Registra o arquivo processado para dedup futuro."""
        data = {
            'file_id': file_info['id'],
            'filename': file_info['title'],
            'processed_at': datetime.now().isoformat(),
            'modified_date': file_info.get('modified_date'),
        }
        with open(settings.STORAGE['ultimo_processado'], 'w') as f:
            json.dump(data, f, indent=2)

    def _carregar_ultimo_processado(self) -> dict:
        try:
            with open(settings.STORAGE['ultimo_processado'], 'r') as f:
                return json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            return {}
