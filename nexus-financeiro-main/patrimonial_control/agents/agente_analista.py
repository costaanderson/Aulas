"""
Agente Analista — usa Grok para extrair posições e rendimentos do PDF.
Substitui o PositionParser regex por extração zero-shot via LLM.
Fallback automático para PositionParser em caso de falha.
"""

import json
import logging
import os
import re
from typing import Optional

import pdfplumber
from pydantic import ValidationError

from models.schemas import RelatorioAnalista


_PROMPT_EXTRACAO = """\
Você é um extrator de dados financeiros especializado em notas XPerformance da XP Investimentos.

Analise o texto abaixo e retorne um JSON com DUAS seções:

1. "posicoes": lista de ativos da seção "POSIÇÃO DETALHADA DOS ATIVOS"
   Campos por ativo: ticker (string ou null), nome (string), classe (string),
   saldo (float em R$), quantidade (float ou null), aloc_porc (float de 0 a 1 ou null),
   rent_mes (float de -1 a 1 ou null), rent_ano (float ou null)

2. "rendimentos": lista de rendimentos pagos da seção "MOVIMENTAÇÕES DA CONTA"
   Incluir apenas lançamentos de rendimento, dividendo ou JCP.
   Campos: ticker_ou_nome (string), renda_mensal (float em R$)

Classes válidas: "Pós Fixado", "Inflação", "Pré Fixado", "Multimercado",
"Renda Variável Brasil", "Alternativo", "Fundos Listados", "Caixa", "Proventos"

Retorne APENAS o JSON válido, sem explicações, sem markdown.

Texto do PDF:
{texto_pdf}
"""


class AgenteAnalista:
    """
    Extrai posições e rendimentos do PDF via Grok zero-shot.
    Valida o output com Pydantic e faz fallback para regex se necessário.
    """

    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self._client = None

    def _get_client(self):
        """Retorna cliente Grok. Levanta RuntimeError se chave ausente."""
        if self._client is None:
            from openai import OpenAI
            from dotenv import load_dotenv
            load_dotenv()
            api_key = os.getenv('XAI_API_KEY')
            if not api_key:
                raise RuntimeError('XAI_API_KEY não encontrada no .env')
            self._client = OpenAI(
                api_key=api_key,
                base_url='https://api.x.ai/v1',
            )
        return self._client

    def _get_openai_client(self):
        """Retorna cliente OpenAI para uso como fallback do Grok."""
        from openai import OpenAI
        from dotenv import load_dotenv
        load_dotenv()
        api_key = os.getenv('OPENAI_API_KEY')
        if not api_key:
            raise RuntimeError('OPENAI_API_KEY não encontrada no .env')
        return OpenAI(api_key=api_key)

    def executar(self, pdf_path: str) -> RelatorioAnalista:
        """
        Extrai posições e rendimentos do PDF.

        Tenta Grok primeiro (com 1 retry), depois fallback para PositionParser regex.

        Returns:
            RelatorioAnalista validado por Pydantic.
        """
        self.logger.info('[Analista] Extraindo texto do PDF...')
        texto_pdf = self._extrair_texto(pdf_path)

        for tentativa in range(1, 3):
            try:
                self.logger.info(f'[Analista] Chamando Grok (tentativa {tentativa}/2)...')
                resultado = self._chamar_grok(texto_pdf)
                self.logger.info(
                    f'[Analista] Grok retornou {len(resultado.posicoes)} posições '
                    f'e {len(resultado.rendimentos)} rendimentos.'
                )
                return resultado
            except Exception as e:
                self.logger.warning(f'[Analista] Tentativa {tentativa} falhou: {type(e).__name__}: {e}')
                if tentativa == 2:
                    break

        # Tentar OpenAI como segundo fallback antes do regex
        try:
            self.logger.info('[Analista] Tentando OpenAI como fallback do Grok...')
            resultado = self._chamar_openai(texto_pdf)
            self.logger.info(
                f'[Analista] OpenAI retornou {len(resultado.posicoes)} posições '
                f'e {len(resultado.rendimentos)} rendimentos.'
            )
            return resultado
        except Exception as e:
            self.logger.warning(f'[Analista] OpenAI também falhou: {e}')

        self.logger.warning('[Analista] Todos os LLMs falharam. Usando fallback PositionParser (regex).')
        return self._fallback_regex(pdf_path)

    def _extrair_texto(self, pdf_path: str) -> str:
        """Extrai texto completo do PDF via pdfplumber."""
        paginas = []
        try:
            with pdfplumber.open(pdf_path) as pdf:
                for page in pdf.pages:
                    text = page.extract_text()
                    if text:
                        paginas.append(text)
        except Exception as e:
            self.logger.error(f'[Analista] Erro ao extrair texto do PDF: {e}')
        return '\n'.join(paginas)

    def _chamar_openai(self, texto_pdf: str) -> RelatorioAnalista:
        """Chama OpenAI (gpt-4o-mini) com o mesmo prompt do Grok."""
        client = self._get_openai_client()
        prompt = _PROMPT_EXTRACAO.format(texto_pdf=texto_pdf[:40000])
        response = client.chat.completions.create(
            model='gpt-4o-mini',
            messages=[{'role': 'user', 'content': prompt}],
            temperature=0,
        )
        raw = response.choices[0].message.content or ''
        raw = self._limpar_markdown(raw)
        data = json.loads(raw)
        return RelatorioAnalista.model_validate(data)

    def _chamar_grok(self, texto_pdf: str) -> RelatorioAnalista:
        """Chama o Grok e valida o JSON retornado com Pydantic."""
        client = self._get_client()
        prompt = _PROMPT_EXTRACAO.format(texto_pdf=texto_pdf[:40000])  # limite seguro de tokens

        response = client.chat.completions.create(
            model='grok-3-mini',
            messages=[{'role': 'user', 'content': prompt}],
            temperature=0,
        )

        raw = response.choices[0].message.content or ''
        raw = self._limpar_markdown(raw)
        data = json.loads(raw)
        return RelatorioAnalista.model_validate(data)

    def _limpar_markdown(self, texto: str) -> str:
        """Remove markdown fence (```json ... ```) se presente."""
        texto = texto.strip()
        texto = re.sub(r'^```(?:json)?\s*', '', texto)
        texto = re.sub(r'\s*```$', '', texto)
        return texto.strip()

    def _fallback_regex(self, pdf_path: str) -> RelatorioAnalista:
        """Usa o PositionParser regex existente como fallback."""
        from data_sources.position_parser import PositionParser
        import pandas as pd

        parser = PositionParser()
        df_pos = parser.extract(pdf_path)
        df_rend = parser.extract_rendimentos(pdf_path)

        import math

        def _to_float_or_none(v):
            try:
                f = float(v)
                return None if math.isnan(f) else f
            except (TypeError, ValueError):
                return None

        def _to_str_or_none(v):
            s = str(v) if v is not None else None
            return None if s in ('None', 'nan', '') else s

        posicoes = []
        for _, row in df_pos.iterrows():
            saldo = _to_float_or_none(row.get('saldo'))
            if not saldo or saldo <= 0:
                continue
            posicoes.append({
                'nome': str(row.get('nome', 'Desconhecido')),
                'classe': str(row.get('classe', 'Outro')),
                'saldo': saldo,
                'ticker': _to_str_or_none(row.get('ticker')),
                'quantidade': _to_float_or_none(row.get('quantidade')),
                'aloc_porc': _to_float_or_none(row.get('aloc_porc')),
                'rent_mes': _to_float_or_none(row.get('rent_mes')),
                'rent_ano': _to_float_or_none(row.get('rent_ano')),
            })

        rendimentos = []
        for _, row in df_rend.iterrows():
            renda = float(row.get('renda_mensal', 0))
            if renda > 0:
                rendimentos.append({
                    'ticker_ou_nome': str(row.get('ticker_ou_nome', '')),
                    'renda_mensal': renda,
                })

        return RelatorioAnalista.model_validate({
            'posicoes': posicoes,
            'rendimentos': rendimentos,
        })
