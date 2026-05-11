import re
import pandas as pd
import pdfplumber

class TextExtractor:
    """Extrai texto e identifica tickers de arquivos PDF."""
    
    def __init__(self):
        self.ticker_regex = re.compile(r'\b[A-Z]{4}[0-9]{2}\b')

    def extract(self, pdf_path: str) -> pd.DataFrame:
        """
        Extrai texto completo do PDF e identifica tickers.
        Retorna DataFrame com ["Ticker", "Comentario"].
        """
        tickers_encontrados = []
        
        try:
            with pdfplumber.open(pdf_path) as pdf:
                for page in pdf.pages:
                    text = page.extract_text()
                    if text:
                        matches = self.ticker_regex.findall(text)
                        for ticker in set(matches):
                            # Aqui poderíamos extrair o parágrafo ao redor do ticker no futuro
                            tickers_encontrados.append({
                                "Ticker": ticker,
                                "Comentario": "Ticker identificado no texto do relatório"
                            })
        except Exception as e:
            print(f"Erro na extração de texto: {e}")
            
        return pd.DataFrame(tickers_encontrados)
