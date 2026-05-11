"""
Parser específico para arquivos XPerformance.
"""

import logging
import pandas as pd
from typing import Dict, List
from .text_extractor import TextExtractor
from .table_extractor import TableExtractor
from .position_parser import PositionParser

try:
    import tabula
    TABULA_AVAILABLE = True
except ImportError:
    TABULA_AVAILABLE = False

try:
    import camelot
    CAMELOT_AVAILABLE = True
except ImportError:
    CAMELOT_AVAILABLE = False

try:
    import pdfplumber
    PDFPLUMBER_AVAILABLE = True
except ImportError:
    PDFPLUMBER_AVAILABLE = False


class XPerformanceParser:
    """Parser para extrair dados de PDFs do XPerformance."""
    
    def __init__(self, extraction_tools=None):
        """
        Inicializa o parser.
        """
        self.logger = logging.getLogger(__name__)
        
        if extraction_tools is None:
            extraction_tools = ['tabula', 'camelot', 'pdfplumber']
        
        self.extraction_tools = extraction_tools
        self.text_extractor = TextExtractor()
        self.table_extractor = TableExtractor()
        self.position_parser = PositionParser()
        
    def parse(self, pdf_path: str) -> Dict:
        """
        Extrai todas as tabelas e textos do PDF XPerformance.
        """
        result = {
            'dataframes': [],
            'tickers': pd.DataFrame(),
            'positions': pd.DataFrame(),
            'rendimentos': pd.DataFrame(),
            'composition': pd.DataFrame(),
            'method': None,
            'success': False
        }
        
        self.logger.info(f"Processando {pdf_path}")
        
        # 1. Extrair Texto e Tickers (fallback)
        self.logger.info("Executando TextExtractor...")
        try:
            result['tickers'] = self.text_extractor.extract(pdf_path)
        except Exception as e:
            self.logger.warning(f"Erro no TextExtractor: {e}")
            result['tickers'] = pd.DataFrame()

        # 1b. Extrair POSIÇÃO DETALHADA (fonte primária de posições)
        self.logger.info("Executando PositionParser...")
        try:
            result['positions'] = self.position_parser.extract(pdf_path)
            result['rendimentos'] = self.position_parser.extract_rendimentos(pdf_path)
        except Exception as e:
            self.logger.warning(f"Erro no PositionParser: {e}")
            result['positions'] = pd.DataFrame()
            result['rendimentos'] = pd.DataFrame()

        # 2. Extrair Tabelas (fluxo legado otimizado)
        all_dfs = []
        
        # --- NOVO: Tentar extrair composição via Regex Primeiro ---
        try:
            df_comp = self._extract_composition_strategy(pdf_path)
            if not df_comp.empty:
                all_dfs.append(df_comp)
                self.logger.info("Tabela de composição adicionada ao fluxo de consolidação.")
        except Exception as e:
            self.logger.warning(f"Erro na extração de composição: {e}")

        methods = []
        
        for tool in self.extraction_tools:
            try:
                dfs = []
                if tool == 'tabula' and TABULA_AVAILABLE:
                    dfs = self._extract_with_tabula(pdf_path)
                elif tool == 'camelot' and CAMELOT_AVAILABLE:
                    dfs = self._extract_with_camelot(pdf_path)
                elif tool == 'pdfplumber' and PDFPLUMBER_AVAILABLE:
                    dfs = self._extract_with_pdfplumber(pdf_path)
                
                if dfs:
                    all_dfs.extend(dfs)
                    methods.append(tool)
                    self.logger.info(f"Extração com {tool}: {len(dfs)} tabelas coletadas")
            except Exception as e:
                self.logger.warning(f"Erro com {tool}: {e}")
                
        if all_dfs:
            result['dataframes'] = all_dfs
            result['method'] = "+".join(methods)
            result['success'] = True
        
        # Se extraiu tickers, também consideramos sucesso
        if not result['success'] and not result['tickers'].empty:
            result['success'] = True
            result['method'] = "text_extractor" if not result['method'] else result['method']
            
        if not result['success']:
            self.logger.error("Nenhuma ferramenta conseguiu extrair dados")
        
        return result
    
    def _extract_with_tabula(self, pdf_path: str) -> List[pd.DataFrame]:
        """Extrai tabelas usando Tabula."""
        self.logger.info("Tentando extração com Tabula...")
        
        dfs_lattice = tabula.read_pdf(pdf_path, pages='all', lattice=True, multiple_tables=True)
        dfs_stream = tabula.read_pdf(pdf_path, pages='all', stream=True, multiple_tables=True)
        
        all_dfs = dfs_lattice + dfs_stream
        
        cleaned_dfs = []
        for df in all_dfs:
            if not df.empty:
                cleaned_df = self._clean_dataframe(df)
                if not cleaned_df.empty and cleaned_df.shape[0] > 0 and cleaned_df.shape[1] > 1:
                    cleaned_dfs.append(cleaned_df)
        
        return cleaned_dfs
    
    def _clean_dataframe(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Limpa e normaliza o DataFrame extraído usando o TableExtractor.
        """
        # 1. Remover colunas e linhas completamente vazias
        df = df.dropna(how='all', axis=0).dropna(how='all', axis=1)
        
        # 2. Limpar nomes das colunas
        df.columns = [str(col).replace('\r', ' ').replace('\n', ' ').strip() for col in df.columns]
        df = df.loc[:, ~df.columns.str.contains('^Unnamed')]
        
        # 3. Limpeza de conteúdo via TableExtractor
        df = df.applymap(lambda x: x.replace('\r', ' ').replace('\n', ' ').strip() if isinstance(x, str) else x)
        df = self.table_extractor.process_dataframe(df)
        
        return df
    
    def _extract_with_camelot(self, pdf_path: str) -> List[pd.DataFrame]:
        """Extrai tabelas usando Camelot."""
        tables = camelot.read_pdf(pdf_path, flavor='lattice', pages='all')
        cleaned_dfs = [self._clean_dataframe(t.df) for t in tables if not t.df.empty]
        return [df for df in cleaned_dfs if not df.empty]
    
    def _extract_with_pdfplumber(self, pdf_path: str) -> List[pd.DataFrame]:
        """Extrai tabelas usando PDFPlumber."""
        dataframes = []
        with pdfplumber.open(pdf_path) as pdf:
            for page in pdf.pages:
                tables = page.extract_tables()
                if tables:
                    for table in tables:
                        if table and len(table) > 1:
                            df = pd.DataFrame(table[1:], columns=table[0])
                            cleaned_df = self._clean_dataframe(df)
                            if not cleaned_df.empty:
                                dataframes.append(cleaned_df)
        return dataframes

    def _extract_composition_strategy(self, pdf_path: str) -> pd.DataFrame:
        """
        Extrai a tabela 'ESTRATÉGIA: COMPOSIÇÃO' com suporte a layouts estruturados.
        """
        self.logger.info("Tentando extrair Estratégia: Composição via Regex (Definitive)...")
        
        try:
            import pdfplumber
            import re
            
            with pdfplumber.open(pdf_path) as pdf:
                full_text = "\n".join([p.extract_text() or "" for p in pdf.pages])
            
            # 1. Localizar Seção ESTRATÉGIA: COMPOSIÇÃO
            # Marker mais flexível para encoding e espaços
            marker_pattern = r'E\s*S\s*T\s*R\s*A\s*T\s*.\s*G\s*I\s*A\s*:\s*C\s*O\s*M\s*P\s*O\s*S\s*I\s*.\s*.\s*O'
            marker = re.search(marker_pattern, full_text, re.IGNORECASE)

            if not marker:
                self.logger.warning("Marker de Estratégia não encontrado.")
                return pd.DataFrame()
                
            start_pos = marker.end()
            # Encontrar o fim da seção (Historico ou Posição Detalhada) para evitar tabelas de benchmarks
            end_match = re.search(r'HISTÓRICO|POSIÇÃO DETALHADA', full_text[start_pos:], re.IGNORECASE)
            end_pos = start_pos + (end_match.start() if end_match else 4000)
            
            raw_section = full_text[start_pos:end_pos]
            
            # Debug logs
            with open("parser_debug.txt", "w", encoding="utf-8") as f:
                f.write(f"DEBUG[Parser]: Section Bound: {start_pos} to {end_pos}\n")
                f.write(f"DEBUG[Parser]: Content Snippet:\n{raw_section[:300]}\n")

            # 2. Regex Alvo: Nome (Peso%) R$ Saldo Retorno%
            # Captura: [Nome], [Peso], [Saldo], [Mês Atual Return]
            # Restringimos o nome para não pegar quebras de linha [^\n()]
            # O retorno pode ser um número com % ou um traço '-'
            target_regex = r'([^\n()]{3,40})\s*\(\s*([-+]?[\d,.]+|-)\s*%\s*\)\s*(?:R\$\s*)?([-+]?[\d,.]+|-)\s*([-+]?[\d,.]+|-)(?:\s*%)?'
            
            matches = list(re.finditer(target_regex, raw_section))
            
            data = []
            for m in matches:
                cls_name = m.group(1).strip()
                peso_str = m.group(2)
                saldo_str = m.group(3)
                ret_str = m.group(4)
                
                # Conversão segura
                def parse_val(s):
                    if s == '-': return 0.0
                    return float(s.replace('.', '').replace(',', '.'))
                
                peso = parse_val(peso_str)
                saldo = parse_val(saldo_str)
                ret_val = parse_val(ret_str)
                
                data.append({
                    'Ativo': cls_name,
                    'Alocacao_Porc': peso,
                    'Valor': saldo,
                    'Variacao_Porc': ret_val,
                    'Tipo_Registro': 'Classe_Estrategia'
                })
            
            if not data:
                self.logger.warning("Nenhum dado estratégico extraído com o regex alvo.")
                return pd.DataFrame()
                
            df_final = pd.DataFrame(data)
            
            # Limpeza e normalização final
            from analytics.metrics import _limpar_nome_categoria, is_ativo_real
            df_final['Ativo'] = df_final['Ativo'].apply(_limpar_nome_categoria)
            df_final = df_final[df_final['Ativo'].apply(is_ativo_real)]
            
            self.logger.info(f"Sucesso: {len(df_final)} classes extraídas.")
            return df_final

        except Exception as e:
            self.logger.error(f"Erro crítico em _extract_composition_strategy: {e}")
            return pd.DataFrame()
