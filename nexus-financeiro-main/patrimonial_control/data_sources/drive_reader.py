"""
Leitor simplificado do Google Drive para XPerformance.
"""

import os
import logging
from datetime import datetime
from pydrive2.auth import GoogleAuth
from pydrive2.drive import GoogleDrive


class DriveReader:
    """Leitor simplificado focado na pasta XPerformance."""
    
    def __init__(self, client_secrets_file, credentials_file, folder_id):
        """
        Inicializa o leitor do Drive.
        
        Args:
            client_secrets_file: Caminho para client_secrets.json
            credentials_file: Caminho para arquivo de credenciais
            folder_id: ID da pasta XPerformance no Drive
        """
        self.logger = logging.getLogger(__name__)
        self.client_secrets_file = client_secrets_file
        self.credentials_file = credentials_file
        self.folder_id = folder_id
        self.drive = None
        
    def authenticate(self):
        """Autentica com Google Drive."""
        try:
            self.logger.info("Autenticando com Google Drive...")
            
            if not os.path.exists(self.client_secrets_file):
                raise FileNotFoundError(
                    f"Arquivo {self.client_secrets_file} não encontrado"
                )
            
            gauth = GoogleAuth()
            gauth.DEFAULT_SETTINGS['client_config_file'] = self.client_secrets_file
            # Forçar access_type=offline para garantir refresh_token
            gauth.DEFAULT_SETTINGS['oauth_scope'] = ['https://www.googleapis.com/auth/drive']
            gauth.DEFAULT_SETTINGS['access_type'] = 'offline'
            gauth.DEFAULT_SETTINGS['approval_prompt'] = 'force'

            # Carregar credenciais salvas
            if os.path.exists(self.credentials_file):
                gauth.LoadCredentialsFile(self.credentials_file)

            # Autenticar
            if gauth.credentials is None:
                # Primeira autenticação
                self.logger.info("Nenhuma credencial encontrada. Iniciando autenticação...")
                gauth.LocalWebserverAuth()
                gauth.SaveCredentialsFile(self.credentials_file)
            elif gauth.access_token_expired:
                # Token expirado, renovar
                self.logger.info("Token expirado. Renovando...")
                try:
                    gauth.Refresh()
                    gauth.SaveCredentialsFile(self.credentials_file)
                except Exception as refresh_error:
                    self.logger.warning(f"Falha ao renovar token: {refresh_error}")
                    self.logger.info("Realizando nova autenticação...")
                    # Remover credenciais antigas e autenticar novamente com offline
                    if os.path.exists(self.credentials_file):
                        os.remove(self.credentials_file)
                    gauth.LocalWebserverAuth()
                    gauth.SaveCredentialsFile(self.credentials_file)
            else:
                # Token válido
                gauth.Authorize()
            
            self.drive = GoogleDrive(gauth)
            self.logger.info("Autenticação concluída!")
            return True
            
        except Exception as e:
            self.logger.error(f"Erro na autenticação: {e}", exc_info=True)
            raise
    
    def get_most_recent_file(self):
        """
        Busca o arquivo PDF mais recente da pasta XPerformance.
        Prioriza a data no nome do arquivo (YYYY-MM/MM-YYYY) e usa a data de modificação como desempate.
        
        Returns:
            dict: Informações do arquivo mais recente ou None
        """
        try:
            self.logger.info(f"Buscando arquivo mais recente na pasta {self.folder_id}")
            
            # Listar arquivos PDF da pasta
            query = f"'{self.folder_id}' in parents and trashed=false and mimeType='application/pdf'"
            file_list = self.drive.ListFile({'q': query}).GetList()
            
            if not file_list:
                self.logger.warning("Nenhum arquivo PDF encontrado na pasta")
                return None
            
            self.logger.info(f"Encontrados {len(file_list)} arquivos PDF no Drive:")
            for f in file_list:
                self.logger.info(f" - {f['title']} (Data Modificação: {f['modifiedDate']})")
            
            import re
            
            def get_sort_key(file_obj):
                title = file_obj['title']
                # 1. Tentar YYYY-MM ou YYYY.MM (ex: 2026-01)
                match_ym = re.search(r'(\d{4})[-.](\d{1,2})', title)
                if match_ym:
                    year, month = match_ym.groups()
                    return (f"{year}-{int(month):02d}", file_obj['modifiedDate'])
                
                # 2. Tentar MM-YYYY ou MM.YYYY (ex: 01-2026)
                match_my = re.search(r'(\d{1,2})[-.](\d{4})', title)
                if match_my:
                    month, year = match_my.groups()
                    return (f"{year}-{int(month):02d}", file_obj['modifiedDate'])
                
                # Fallback: apenas data de modificação
                return ("0000-00", file_obj['modifiedDate'])
            
            # Ordenar (decrescente)
            sorted_files = sorted(
                file_list,
                key=get_sort_key,
                reverse=True
            )
            
            most_recent = sorted_files[0]
            
            file_info = {
                'id': most_recent['id'],
                'title': most_recent['title'],
                'modified_date': most_recent['modifiedDate'],
                'size': most_recent.get('fileSize', 'unknown'),
                'file_object': most_recent
            }
            
            self.logger.info(
                f"Arquivo SELECIONADO como mais recente: {file_info['title']} "
                f"(Chave de ordenação: {get_sort_key(most_recent)[0]})"
            )
            
            return file_info
            
        except Exception as e:
            self.logger.error(f"Erro ao buscar arquivo: {e}", exc_info=True)
            raise
    
    def download_file(self, file_info, local_path):
        """
        Baixa arquivo do Drive.
        
        Args:
            file_info: Dicionário com informações do arquivo
            local_path: Caminho local para salvar
            
        Returns:
            bool: True se sucesso
        """
        try:
            self.logger.info(f"Baixando {file_info['title']}...")
            
            file_obj = file_info['file_object']
            file_obj.GetContentFile(local_path)
            
            if os.path.exists(local_path):
                file_size = os.path.getsize(local_path)
                self.logger.info(f"Download concluído: {file_size} bytes")
                return True
            else:
                self.logger.error("Arquivo não foi criado")
                return False
                
        except Exception as e:
            self.logger.error(f"Erro ao baixar arquivo: {e}", exc_info=True)
            return False
