"""
Nexus Financeiro — Orquestrador Agno
Executa o pipeline em 4 etapas sequenciais:
  1. Ingestão  (Drive + dedup)
  2. Analista  (Grok → JSON Pydantic)
  3. Calculador (pandas + yfinance)
  4. Consultor  (Grok → narrativa consultiva)
"""

import argparse
import logging
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from dotenv import load_dotenv
load_dotenv()

from config import settings
from agents.agente_ingestao import AgenteIngestao
from agents.agente_analista import AgenteAnalista
from agents.agente_calculador import AgenteCalculador
from agents.agente_consultor import AgenteConsultor
from data_sources.xperformance_parser import XPerformanceParser


def setup_logging():
    logging.basicConfig(
        level=getattr(logging, settings.LOGGING['level']),
        format=settings.LOGGING['format'],
        datefmt=settings.LOGGING['date_format'],
    )


def parse_arguments():
    parser = argparse.ArgumentParser(description='Nexus Financeiro — Pipeline Agno')
    parser.add_argument('--reprocess', action='store_true',
                        help='Força reprocessamento mesmo se o arquivo já foi processado')
    parser.add_argument('--debug', action='store_true',
                        help='Ativa logs detalhados')
    return parser.parse_args()


def main():
    args = parse_arguments()
    setup_logging()

    if args.debug:
        logging.getLogger().setLevel(logging.DEBUG)

    logger = logging.getLogger(__name__)

    os.makedirs(settings.STORAGE['directory'], exist_ok=True)
    os.makedirs(settings.STORAGE['temp_directory'], exist_ok=True)

    print('=' * 70)
    print('Nexus Financeiro — Pipeline Agno Teams')
    print('=' * 70)

    # ── Etapa 1: Ingestão ──────────────────────────────────────────────
    agente_ingestao = AgenteIngestao()
    handoff_ingestao = agente_ingestao.executar(force_reprocess=args.reprocess)

    if handoff_ingestao is None:
        print('\n[INFO] Nenhum arquivo novo para processar.')
        return

    pdf_path = handoff_ingestao['pdf_path']
    file_info = handoff_ingestao['file_info']
    print(f'\n[OK] Ingestão: {file_info["title"]}')

    # ── Etapa 2: Analista (Grok) ───────────────────────────────────────
    agente_analista = AgenteAnalista()
    relatorio_analista = agente_analista.executar(pdf_path)
    print(
        f'[OK] Analista: {len(relatorio_analista.posicoes)} posições, '
        f'{len(relatorio_analista.rendimentos)} rendimentos'
    )

    # Extrair tabelas de composição via parser legado (para histórico de classes)
    dataframes_legado = []
    try:
        parser = XPerformanceParser(extraction_tools=settings.PDF_PROCESSING['extraction_tools'])
        result_legado = parser.parse(pdf_path)
        if result_legado.get('success'):
            dataframes_legado = result_legado.get('dataframes', [])
    except Exception as e:
        logger.warning(f'Parser legado falhou (histórico pode ficar desatualizado): {e}')

    # Extrair mês de referência do nome do arquivo
    import re
    mes_ref_match = re.search(r'(\d{4})[.\-](\d{2})', file_info['title'])
    mes_referencia = f"{mes_ref_match.group(1)}-{mes_ref_match.group(2)}" if mes_ref_match else None

    # ── Etapa 3: Calculador ────────────────────────────────────────────
    agente_calculador = AgenteCalculador()
    resultados = agente_calculador.executar(relatorio_analista, dataframes_legado)
    print('[OK] Calculador: enriquecimento e projeções concluídos')

    # ── Etapa 4: Consultor (Grok) ──────────────────────────────────────
    agente_consultor = AgenteConsultor()
    caminho_relatorio = agente_consultor.executar(resultados, mes_referencia)
    print(f'[OK] Consultor: relatório salvo em {caminho_relatorio}')

    # Registrar arquivo processado (dedup)
    agente_ingestao.salvar_processado(file_info)

    # Limpar temp
    if settings.PDF_PROCESSING.get('cleanup_temp_files', True):
        if os.path.exists(pdf_path):
            os.remove(pdf_path)

    print(f'\n{"=" * 70}')
    print('[OK] Pipeline Agno concluído com sucesso!')
    print(f'{"=" * 70}')


if __name__ == '__main__':
    main()
