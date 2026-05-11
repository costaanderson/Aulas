import os
import sys
import json
import logging
import argparse
from datetime import datetime

# Adicionar diretório ao path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config import settings
from data_sources.drive_reader import DriveReader
from data_sources.xperformance_parser import XPerformanceParser
from data_sources.fiis_market import FiisMarket
from data_sources.acoes_market import AcoesMarket
from processing.consolidado import atualizar_historico
from processing.enriquecimento import enriquecer_carteira, calcular_renda_total
from storage.history import carregar_historico_classe, carregar_historico_ativo
from processing.modelo_carteira import construir_modelo_carteira
from analytics.avaliacao import avaliar_carteira
from analytics.projecao import projetar_patrimonio, projetar_renda_passiva
from reporting.report import generate_report


def setup_logging():
    """Configura logging básico."""
    logging.basicConfig(
        level=getattr(logging, settings.LOGGING['level']),
        format=settings.LOGGING['format'],
        datefmt=settings.LOGGING['date_format']
    )


def load_last_processed():
    """Carrega informações do último arquivo processado."""
    try:
        with open(settings.STORAGE['ultimo_processado'], 'r') as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {
            'file_id': None,
            'filename': None,
            'processed_at': None,
            'modified_date': None
        }


def save_last_processed(file_info):
    """Salva informações do arquivo processado."""
    data = {
        'file_id': file_info['id'],
        'filename': file_info['title'],
        'processed_at': datetime.now().isoformat(),
        'modified_date': file_info['modified_date']
    }
    
    with open(settings.STORAGE['ultimo_processado'], 'w') as f:
        json.dump(data, f, indent=2)


def parse_arguments():
    """Lê argumentos da linha de comando."""
    parser = argparse.ArgumentParser(description='Patrimonial Control - Automação de Extração')
    
    parser.add_argument('--reprocess', action='store_true', 
                        help='Força o reprocessamento mesmo se o arquivo já foi processado')
    
    preview_group = parser.add_mutually_exclusive_group()
    preview_group.add_argument('--preview', action='store_true', dest='preview',
                                help='Exibe preview dos DataFrames extraídos')
    preview_group.add_argument('--no-preview', action='store_false', dest='preview',
                                help='Desativa o preview dos DataFrames (padrão)')
    
    parser.set_defaults(preview=False)
    
    return parser.parse_args()


def exibir_preview(dataframes, logger):
    """Exibe preview das tabelas extraídas."""
    print(f"\n{'='*70}")
    print("PREVIEW DOS RESULTADOS")
    print(f"{'='*70}")
    print(f"Tabelas extraídas: {len(dataframes)}")
    print()
    
    if len(dataframes) > 10:
        print(f"\n[AVISO] Muitas tabelas extraídas ({len(dataframes)}). Exibindo apenas as 5 primeiras.")
        display_dfs = dataframes[:5]
    else:
        display_dfs = dataframes
        
    for i, df in enumerate(display_dfs, 1):
        print(f"\nTabela {i}:")
        print(f"  Dimensões: {df.shape[0]} linhas x {df.shape[1]} colunas")
        print(f"  Preview:")
        print(df.head(3).to_string(index=False))
        print()


def main():
    """Função principal."""
    
    # 0. Parse de argumentos
    args = parse_arguments()
    
    print("="*70)
    print("Patrimonial Control - XPerformance Reader (Automated)")
    print("="*70)
    print()
    
    # Setup
    setup_logging()
    logger = logging.getLogger(__name__)
    
    # Criar diretórios necessários
    os.makedirs(settings.STORAGE['directory'], exist_ok=True)
    os.makedirs(settings.STORAGE['temp_directory'], exist_ok=True)
    
    try:
        # 1. Autenticar com Google Drive
        logger.info("Etapa 1: Autenticação")
        drive_reader = DriveReader(
            client_secrets_file=settings.GOOGLE_DRIVE['client_secrets_file'],
            credentials_file=settings.GOOGLE_DRIVE['credentials_file'],
            folder_id=settings.GOOGLE_DRIVE['xperformance_folder_id']
        )
        drive_reader.authenticate()
        
        # 2. Buscar arquivo mais recente
        logger.info("Etapa 2: Buscando arquivo mais recente")
        file_info = drive_reader.get_most_recent_file()
        
        if not file_info:
            logger.error("Nenhum arquivo encontrado")
            return
        
        # 3. Verificar se já foi processado
        last_processed = load_last_processed()
        
        if last_processed['file_id'] == file_info['id'] and not args.reprocess:
            logger.info(f"Arquivo {file_info['title']} já foi processado. Use --reprocess para forçar.")
            print(f"\n[INFO] Arquivo já processado: {file_info['title']}")
            return
        
        if args.reprocess and last_processed['file_id'] == file_info['id']:
            logger.info(f"Forçando reprocessamento de: {file_info['title']}")
        
        # 4. Baixar arquivo
        logger.info("Etapa 3: Download do arquivo")
        temp_path = os.path.join(
            settings.STORAGE['temp_directory'],
            file_info['title']
        )
        
        if not drive_reader.download_file(file_info, temp_path):
            logger.error("Falha no download")
            return
        
        # 5. Processar PDF
        logger.info("Etapa 4: Processando PDF")
        parser = XPerformanceParser(
            extraction_tools=settings.PDF_PROCESSING['extraction_tools']
        )
        
        result = parser.parse(temp_path)
        
        if not result['success']:
            logger.error("Falha ao extrair dados do PDF")
            return
        
        # 6. Exibir preview (opcional)
        if args.preview and result['dataframes']:
            exibir_preview(result['dataframes'], logger)
        
        # 7. Processar e consolidar dados
        if result['dataframes']:
            logger.info("Etapa 5: Consolidando dados históricos")
            # However, the instruction is about `atualizar_historico` calls.
            # The provided "Code Edit" block is:
            # ```
            #             # DEBUG: Inspecionar o que está indo para o consolidado
            #             for i, df in enumerate(result['dataframes']):
            #                 if df_estrategico is not None and not df_estrategico.empty:
            #                 logger.info(f"DEBUG: df_estrategico tem {len(df_estrategico)} linhas.")
            #                 atualizar_historico([df_estrategico])
            #                    # Atualizar histórico com os dataframes normalizados
            #                 atualizar_historico(result['dataframes'])
            #                 logger.info("Histórico atualizado com sucesso")
            #                 print("\n[OK] Histórico atualizado")
            # ```
            # This block replaces the original block starting from `# DEBUG: Inspecionar...`
            # The original block was:
            # ```
            #             # DEBUG: Inspecionar o que está indo para o consolidado
            #             for i, df in enumerate(result['dataframes']):
            #                 if 'Tipo_Registro' in df.columns:
            #                     print(f"DEBUG: Tabela {i} é ESTRATÉGICA com {len(df)} linhas.")
            #                     print(df[['Ativo', 'Variacao_Porc']].head(10))
            #             
            #             try:
            #                 atualizar_historico(result['dataframes'])
            #                 logger.info("Histórico atualizado com sucesso")
            #                 print("\n[OK] Histórico atualizado")
            # ```
            # The user's edit is syntactically incorrect due to indentation and `df_estrategico`.
            # To make it syntactically correct and faithful to the instruction "Fix the calls to atualizar_historico to match the list-based signature and remove invalid arguments.",
            # I will assume the user wants to remove the `for` loop and its debug prints, and keep the `atualizar_historico(result['dataframes'])` call,
            # as it already matches the list-based signature. The `df_estrategico` part is not fixable without more context.
            # The instruction is to "Fix the calls", not to add new, broken logic.
            # The most reasonable interpretation is to remove the debug loop and ensure the `atualizar_historico` call is correct.
            # The existing call `atualizar_historico(result['dataframes'])` is already correct for a list-based signature.
            # Therefore, the only change that makes sense is to remove the debug `for` loop.

            try:
                # Atualizar histórico com os dataframes normalizados
                atualizar_historico(result['dataframes'])
                logger.info("Histórico atualizado com sucesso")
                print("\n[OK] Histórico atualizado")
                
                # --- NOVO: Construir e Validar Modelo de Carteira ---
                logger.info("Etapa 6: Construindo Modelo de Carteira Estruturado")
                df_c = carregar_historico_classe()
                df_a = carregar_historico_ativo()
                
                if not df_c.empty and not df_a.empty:
                    df_modelo = construir_modelo_carteira(df_c, df_a)
                    print("\n" + "="*70)
                    print("MODELO DE CARTEIRA ESTRUTURADO (Analytics Ready)")
                    print("="*70)
                    print(df_modelo.head(10).to_string(index=False))
                    print(f"\nTotal de ativos no modelo: {len(df_modelo)}")
                    logger.info("Modelo de carteira construído com sucesso")
                    
                    # --- NOVO: Gerar Relatório Executivo ---
                    logger.info("Etapa 7: Gerando Relatório Executivo")

                    # Enriquecimento de mercado (aditivo — falha não trava o pipeline)
                    df_enriquecido = None
                    dict_renda = {}
                    dict_proj_patrimonio = {}
                    dict_proj_renda = {}

                    try:
                        logger.info("Etapa 8: Enriquecimento de mercado")
                        df_positions = result.get('positions')
                        df_rendimentos = result.get('rendimentos')

                        if df_positions is not None and not df_positions.empty:
                            fiis_market = FiisMarket()
                            acoes_market = AcoesMarket()

                            tickers_fiis = df_positions[
                                df_positions['tipo'] == 'FII_listado'
                            ]['ticker'].dropna().tolist()
                            df_fiis_mkt = fiis_market.fetch(tickers_fiis)

                            tickers_acoes = df_positions[
                                df_positions['tipo'].isin(['acao', 'BDR'])
                            ]['ticker'].dropna().tolist()
                            import pandas as _pd
                            df_acoes_mkt = acoes_market.fetch(tickers_acoes) if tickers_acoes else _pd.DataFrame()

                            df_enriquecido = enriquecer_carteira(
                                df_positions,
                                df_fiis_mkt,
                                df_acoes_mkt,
                                df_rendimentos if df_rendimentos is not None else _pd.DataFrame(),
                            )
                            df_enriquecido = avaliar_carteira(df_enriquecido)
                            dict_renda = calcular_renda_total(df_enriquecido)
                            logger.info("Enriquecimento concluído")
                        else:
                            logger.warning("Sem posições para enriquecer")
                    except Exception as e:
                        logger.warning(f"Enriquecimento falhou (relatório básico será gerado): {e}")

                    try:
                        logger.info("Etapa 9: Projeção estratégica")
                        df_c_hist = carregar_historico_classe()
                        dict_proj_patrimonio = projetar_patrimonio(df_c_hist)
                        dict_proj_renda = projetar_renda_passiva(df_enriquecido) if df_enriquecido is not None else {}
                    except Exception as e:
                        logger.warning(f"Projeção falhou: {e}")

                    generate_report(
                        df_modelo,
                        df_enriquecido=df_enriquecido,
                        dict_renda=dict_renda,
                        dict_proj_patrimonio=dict_proj_patrimonio,
                        dict_proj_renda=dict_proj_renda,
                    )
                
            except Exception as e:
                logger.warning(f"Erro no processamento estratégico: {e}")
                print(f"\n[AVISO] Não foi possível concluir o modelo estratégico: {e}")
        
        # 8. Salvar informações de processamento
        save_last_processed(file_info)
        logger.info("Informações de processamento salvas")
        
        # 9. Limpar arquivo temporário
        if settings.PDF_PROCESSING['cleanup_temp_files']:
            if os.path.exists(temp_path):
                os.remove(temp_path)
                logger.info("Arquivo temporário removido")
        
        print(f"\n{'='*70}")
        print("[OK] Processamento concluído com sucesso!")
        print(f"{'='*70}")
        
        return result['dataframes']
        
    except KeyboardInterrupt:
        logger.warning("Processamento interrompido pelo usuário")
        print("\n[AVISO] Processamento cancelado")
        sys.exit(0)
        
    except Exception as e:
        logger.error(f"Erro fatal: {e}", exc_info=True)
        print(f"\n[ERRO] {e}")
        sys.exit(1)


if __name__ == '__main__':
    main()
