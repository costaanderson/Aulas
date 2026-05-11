"""
Parser da seção POSIÇÃO DETALHADA do PDF XPerformance.
Extrai posições individuais com ticker, saldo, classe e tipo.
Também extrai rendimentos de FIIs fechados via seção MOVIMENTAÇÕES.
"""

import re
import logging
import pandas as pd
import pdfplumber
from typing import Optional


# Classes estratégicas reconhecidas no PDF XPerformance
CLASSES_XP = [
    'Pós Fixado', 'Inflação', 'Pré Fixado', 'Multimercado',
    'Renda Variável Brasil', 'Alternativo', 'Fundos Listados',
    'Caixa', 'Proventos'
]

# Padrão BR para valores monetários: 1.234,56
_RE_VALOR = r'R\$\s*([\d.,]+)'
# Padrão para percentual: 1,23% ou -1,23%
_RE_PORC = r'([-+]?[\d.,]+)%'
# Padrão de linha de ativo: nome ... R$ valor ... qtd ... aloc% ... rent_mes%
_RE_ATIVO = re.compile(
    r'^(.+?)\s+R\$\s*([\d.,]+)\s+([\d.,]+|-)\s+([\d.,]+)%\s+([-+]?[\d.,]+)%\s+([-+]?[\d.,]+)%',
    re.UNICODE
)
# Tickers: XXXX11, XXXX3, XXXX4, XXXX33, XXXX34
_RE_TICKER = re.compile(r'\b([A-Z]{4}[0-9]{1,2})\b')


def _parse_br_float(s: str) -> Optional[float]:
    """Converte string BR (1.234,56) para float. Retorna None se inválido."""
    if not s or s == '-':
        return None
    s = s.strip().replace('.', '').replace(',', '.')
    try:
        return float(s)
    except ValueError:
        return None


def _classify_type(ticker: str, nome: str, classe: str) -> str:
    """Classifica o tipo do ativo por heurística."""
    nome_up = nome.upper()
    # FII fechado/feeder: tem "FII" no nome e "Feeder", "Fechado" ou é um fundo RL sem ticker de bolsa
    if 'FII' in nome_up and any(k in nome_up for k in ['FEEDER', 'FECHADO', 'RL', 'PRIME']):
        return 'FII_fechado'
    if not ticker:
        return 'fundo_aberto'
    # BDR: termina em 33 ou 34
    if re.search(r'[A-Z]{4}(33|34)$', ticker):
        return 'BDR'
    # FII listado: termina em 11 e está em Fundos Listados
    if ticker.endswith('11'):
        return 'FII_listado'
    # Ação: termina em 1 dígito (3, 4, 5, 6)
    if re.search(r'[A-Z]{4}[3-9]$', ticker):
        return 'acao'
    return 'outro'


def _extract_ticker_from_name(nome: str) -> Optional[str]:
    """Extrai ticker de um nome de ativo, se houver."""
    matches = _RE_TICKER.findall(nome.upper())
    # Preferir o primeiro match que parece ser o nome principal
    if matches:
        return matches[0]
    return None


class PositionParser:
    """
    Extrai a seção POSIÇÃO DETALHADA DOS ATIVOS do PDF XPerformance.
    Também extrai rendimentos de FIIs fechados da seção MOVIMENTAÇÕES.
    """

    def __init__(self):
        self.logger = logging.getLogger(__name__)

    def extract(self, pdf_path: str) -> pd.DataFrame:
        """
        Extrai posições individuais do PDF.

        Returns:
            DataFrame com colunas: ticker, nome, classe, tipo,
            saldo, quantidade, aloc_porc, rent_mes, rent_ano
        """
        rows = []
        current_class = None

        try:
            with pdfplumber.open(pdf_path) as pdf:
                in_section = False

                for page in pdf.pages:
                    text = page.extract_text() or ''

                    # Detectar início da seção POSIÇÃO DETALHADA
                    if 'POSIÇÃO DETALHADA DOS ATIVOS' in text or 'POSI' in text and 'DETALHADA' in text:
                        in_section = True

                    if not in_section:
                        continue

                    # Parar após MOVIMENTAÇÕES
                    if 'MOVIMENTAÇÕES DA CONTA' in text and in_section and rows:
                        break

                    lines = text.split('\n')
                    for line in lines:
                        line = line.strip()
                        if not line:
                            continue

                        # Verificar se é um cabeçalho de classe
                        for cls in CLASSES_XP:
                            if line.startswith(cls) and 'R$' in line:
                                current_class = cls
                                break
                        else:
                            # Linha de ativo individual
                            if current_class and 'R$' in line:
                                row = self._parse_asset_line(line, current_class)
                                if row:
                                    rows.append(row)

        except Exception as e:
            self.logger.error(f'Erro ao extrair POSIÇÃO DETALHADA: {e}')

        if not rows:
            self.logger.warning('PositionParser: nenhuma posição extraída — verifique layout do PDF')
            return pd.DataFrame(columns=[
                'ticker', 'nome', 'classe', 'tipo',
                'saldo', 'quantidade', 'aloc_porc', 'rent_mes', 'rent_ano'
            ])

        df = pd.DataFrame(rows)
        self.logger.info(f'PositionParser: {len(df)} posições extraídas de {df["classe"].nunique()} classes')
        return df

    def _parse_asset_line(self, line: str, classe: str) -> Optional[dict]:
        """Parseia uma linha de ativo da POSIÇÃO DETALHADA."""
        # Extrair valores numéricos em ordem: R$ saldo, qtd, aloc%, rent_mes%, rent_ano%
        valores_rs = re.findall(r'R\$\s*([\d.,]+)', line)
        porcentagens = re.findall(r'([-+]?[\d.,]+)%', line)

        if not valores_rs or len(porcentagens) < 2:
            return None

        saldo = _parse_br_float(valores_rs[0])
        if not saldo or saldo <= 0:
            return None

        # Nome: tudo antes do primeiro R$
        nome_raw = re.split(r'R\$', line)[0].strip()
        if not nome_raw or len(nome_raw) < 2:
            return None

        # Quantidade: primeiro número entre R$ e primeiro %
        meio = re.split(r'R\$[\s\d.,]+', line)
        qtd = None
        if len(meio) > 1:
            qtd_match = re.match(r'\s*([\d.,]+|-)', meio[1])
            if qtd_match:
                qtd = _parse_br_float(qtd_match.group(1))

        aloc = _parse_br_float(porcentagens[0]) if porcentagens else None
        rent_mes = _parse_br_float(porcentagens[1]) if len(porcentagens) > 1 else None
        rent_ano = _parse_br_float(porcentagens[2]) if len(porcentagens) > 2 else None

        # Extrair ticker do nome
        ticker = _extract_ticker_from_name(nome_raw)
        tipo = _classify_type(ticker or '', nome_raw, classe)

        return {
            'ticker': ticker,
            'nome': nome_raw,
            'classe': classe,
            'tipo': tipo,
            'saldo': saldo,
            'quantidade': qtd,
            'aloc_porc': aloc / 100.0 if aloc is not None else None,
            'rent_mes': rent_mes / 100.0 if rent_mes is not None else None,
            'rent_ano': rent_ano / 100.0 if rent_ano is not None else None,
        }

    def extract_rendimentos(self, pdf_path: str) -> pd.DataFrame:
        """
        Extrai rendimentos pagos de FIIs fechados e FIIs listados
        da seção MOVIMENTAÇÕES do PDF (janela de 30 dias).

        Returns:
            DataFrame com colunas: ticker_ou_nome, renda_mensal, data_pagamento, renda_confianca
        """
        rows = []
        # Padrões de rendimento nas movimentações
        patterns = [
            # RENDIMENTOS DE CLIENTES JMBI11 S/ 90  R$ 115,20
            re.compile(
                r'RENDIMENTOS DE CLIENTES\s+(\w+)\s+S/\s+[\d,]+\s+R\$\s*([\d.,]+)',
                re.IGNORECASE
            ),
            # RENDIMENTO FUNDO FECHADO BALCÃO XPLP11 - XP Logistic ...  R$ 78,00
            re.compile(
                r'RENDIMENTO FUNDO FECHADO BAL[CÃ]+O\s+(.+?)\s+\d{7}\s+R\$\s*([\d.,]+)',
                re.IGNORECASE
            ),
            # JUROS S/ CAPITAL DE CLIENTES CPLE3 S/ 100  R$ 31,48
            re.compile(
                r'JUROS S/ CAPITAL DE CLIENTES\s+(\w+)\s+S/\s+[\d,]+\s+R\$\s*([\d.,]+)',
                re.IGNORECASE
            ),
        ]

        try:
            with pdfplumber.open(pdf_path) as pdf:
                in_mov = False
                for page in pdf.pages:
                    text = page.extract_text() or ''
                    if 'MOVIMENTAÇÕES DA CONTA' in text:
                        in_mov = True
                    if not in_mov:
                        continue

                    for pat in patterns:
                        for match in pat.finditer(text):
                            nome = match.group(1).strip()
                            valor = _parse_br_float(match.group(2))
                            if valor and valor > 0:
                                # Extrair ticker se possível
                                tk = _extract_ticker_from_name(nome) or nome[:10]
                                rows.append({
                                    'ticker_ou_nome': tk,
                                    'renda_mensal': valor,
                                    'renda_confianca': 'media',
                                })

        except Exception as e:
            self.logger.error(f'Erro ao extrair rendimentos de movimentações: {e}')

        if not rows:
            return pd.DataFrame(columns=['ticker_ou_nome', 'renda_mensal', 'renda_confianca'])

        # Agregar por ticker (pode aparecer em múltiplas páginas)
        df = pd.DataFrame(rows)
        df = df.groupby('ticker_ou_nome', as_index=False).agg(
            renda_mensal=('renda_mensal', 'sum'),
            renda_confianca=('renda_confianca', 'first')
        )
        self.logger.info(f'PositionParser: {len(df)} rendimentos extraídos das movimentações')
        return df
