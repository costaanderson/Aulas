import pandas as pd
import re

class TableExtractor:
    """Limpa e estrutura tabelas de dados financeiros."""
    
    def clean_currency(self, value):
        """Remove R$, pontos de milhar e converte vírgula para ponto."""
        if pd.isna(value) or not isinstance(value, str):
            return value
        
        clean_val = value.replace('R$', '').replace('.', '').replace(',', '.').strip()
        try:
            return float(clean_val)
        except ValueError:
            return value

    def clean_percentage(self, value):
        """Remove % e converte para float."""
        if pd.isna(value) or not isinstance(value, str):
            return value
            
        clean_val = value.replace('%', '').replace(',', '.').strip()
        try:
            return float(clean_val) / 100
        except ValueError:
            return value

    def process_dataframe(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Aplica limpeza e normalização ao DataFrame.
        """
        if df is None or df.empty:
            return df
            
        # Tentar identificar colunas numéricas candidatas
        for col in df.columns:
            # Garantir que estamos lidando com uma Series (evitar erro se houver colunas duplicadas)
            series = df[col]
            if isinstance(series, pd.DataFrame):
                # Se houver duplicatas, pegamos a primeira
                series = series.iloc[:, 0]
                
            sample = series.astype(str).str.cat(sep=' ')
            
            if 'R$' in sample:
                df[col] = series.apply(self.clean_currency)
            elif '%' in sample:
                df[col] = series.apply(self.clean_percentage)
                
        return df
