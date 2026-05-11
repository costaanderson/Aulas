"""
Agente Consultor — usa Grok para gerar narrativa consultiva.
Recebe os resultados calculados e produz relatório em português
conectando explicitamente as duas metas patrimoniais.
"""

import logging
import os
from datetime import datetime

from config import settings


_PROMPT_CONSULTIVO = """\
Você é um consultor financeiro especializado em investimentos pessoais para o mercado brasileiro.

Analise os dados abaixo da carteira do investidor e gere um relatório consultivo completo em português.

INSTRUÇÕES:
- Escreva em linguagem direta, profissional e encorajadora
- Conecte explicitamente o estado atual às duas metas: Meta 1 (R$500k em patrimônio) e Meta 2 (R$4k/mês em renda passiva)
- Para renda fixa com retorno negativo no mês, explique que pode ser marcação a mercado (não perda realizada se mantido até vencimento)
- Destaque os alertas de avaliação dos FIIs e ações (DY baixo, P/VP elevado, tendência baixista)
- Seja específico com números — use os dados fornecidos
- Estruture com seções claras usando títulos em MAIÚSCULAS

DADOS DA CARTEIRA:
{contexto}

Gere o relatório consultivo completo agora:
"""


class AgenteConsultor:
    """
    Gera narrativa consultiva via Grok com base nos resultados calculados.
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
        from openai import OpenAI
        from dotenv import load_dotenv
        load_dotenv()
        api_key = os.getenv('OPENAI_API_KEY')
        if not api_key:
            raise RuntimeError('OPENAI_API_KEY não encontrada no .env')
        return OpenAI(api_key=api_key)

    def executar(self, resultados: dict, mes_referencia: str = None) -> str:
        """
        Gera e salva o relatório consultivo.

        Args:
            resultados: dict com df_modelo, df_enriquecido, dict_renda,
                        dict_proj_patrimonio, dict_proj_renda
            mes_referencia: ex: "2026-03"

        Returns:
            Caminho do arquivo salvo.
        """
        self.logger.info('[Consultor] Montando contexto para o Grok...')
        contexto = self._montar_contexto(resultados)

        self.logger.info('[Consultor] Chamando Grok para narrativa consultiva...')
        try:
            narrativa = self._chamar_grok(contexto)
        except Exception as e:
            self.logger.warning(f'[Consultor] Grok falhou: {e}. Tentando OpenAI...')
            try:
                narrativa = self._chamar_openai(contexto)
                self.logger.info('[Consultor] OpenAI gerou a narrativa com sucesso.')
            except Exception as e2:
                self.logger.warning(f'[Consultor] OpenAI também falhou: {e2}. Usando fallback estruturado.')
                narrativa = self._fallback_texto_estruturado(resultados)

        relatorio = self._montar_relatorio(narrativa, mes_referencia)
        caminho = self._salvar(relatorio)
        self.logger.info(f'[Consultor] Relatório salvo em {caminho}')
        return caminho

    def _montar_contexto(self, resultados: dict) -> str:
        """Serializa os dados calculados em texto estruturado para o prompt."""
        linhas = []

        # Modelo de carteira
        df_modelo = resultados.get('df_modelo')
        if df_modelo is not None and not df_modelo.empty:
            patrimonio = df_modelo.get('Saldo_Real', df_modelo.get('Valor', None))
            if patrimonio is not None:
                total = float(patrimonio.sum()) if hasattr(patrimonio, 'sum') else 0
                linhas.append(f'PATRIMÔNIO TOTAL: R${total:,.2f}')
                linhas.append(f'META 1 (R$500.000): {total/500000*100:.1f}% atingido')
                linhas.append('')

            # Performance e composição
            if 'Classe' in df_modelo.columns:
                linhas.append('COMPOSIÇÃO E PERFORMANCE POR CLASSE:')
                for _, row in df_modelo.iterrows():
                    classe = row.get('Classe', '')
                    peso = row.get('Peso_Porc', row.get('Peso', ''))
                    saldo = row.get('Saldo_Real', row.get('Valor', ''))
                    retorno = row.get('Retorno_Mes', row.get('Retorno', ''))
                    lucro = row.get('Lucro_Mes', row.get('Lucro', ''))
                    linhas.append(
                        f'  {classe}: peso={_fmt_pct(peso)}, '
                        f'saldo=R${_fmt_num(saldo)}, '
                        f'retorno={_fmt_pct(retorno)}, '
                        f'lucro=R${_fmt_num(lucro)}'
                    )
                linhas.append('')

        # Renda passiva
        dict_renda = resultados.get('dict_renda', {})
        if dict_renda:
            renda_total = dict_renda.get('renda_total_mensal', 0)
            linhas.append(f'RENDA PASSIVA ATUAL: R${renda_total:,.2f}/mês')
            linhas.append(f'  FIIs listados: R${dict_renda.get("renda_fiis_listados", 0):,.2f}/mês')
            linhas.append(f'  FIIs fechados: R${dict_renda.get("renda_fiis_fechados", 0):,.2f}/mês')
            linhas.append(f'  Ações/BDRs:    R${dict_renda.get("renda_acoes", 0):,.2f}/mês')
            if dict_renda.get('alerta_concentracao'):
                linhas.append(f'  ALERTA: {dict_renda["alerta_concentracao"]}')
            linhas.append('')

        # Projeção de renda
        dict_proj_renda = resultados.get('dict_proj_renda', {})
        if dict_proj_renda and not dict_proj_renda.get('erro'):
            meta_renda = dict_proj_renda.get('renda_meta_mensal', 4000)
            gap = dict_proj_renda.get('gap_renda', 0)
            dy_medio = dict_proj_renda.get('dy_medio_carteira', 0)
            capital_need = dict_proj_renda.get('capital_necessario_adicional', 0)
            linhas.append(f'META 2 (R${meta_renda:,.0f}/mês em renda passiva):')
            linhas.append(f'  Gap: R${gap:,.2f}/mês')
            linhas.append(f'  DY médio atual: {dy_medio*100:.1f}% ao ano')
            linhas.append(f'  Capital adicional necessário: R${capital_need:,.2f}')
            linhas.append('')

        # Projeção de patrimônio
        dict_proj_pat = resultados.get('dict_proj_patrimonio', {})
        if dict_proj_pat and not dict_proj_pat.get('erro'):
            data_meta = dict_proj_pat.get('data_estimada_meta', 'N/D')
            aporte = dict_proj_pat.get('aporte_mensal', 0)
            retorno_anual = dict_proj_pat.get('retorno_medio_anual', 0)
            cenarios = dict_proj_pat.get('cenarios', {})
            linhas.append('PROJEÇÃO META 1 (R$500k):')
            linhas.append(f'  Data estimada (cenário base): {data_meta}')
            linhas.append(f'  Aporte mensal: R${aporte:,.2f}')
            linhas.append(f'  Retorno médio histórico: {retorno_anual*100:.1f}% ao ano')
            if cenarios:
                linhas.append(f'  Cenário conservador: {cenarios.get("conservador", {}).get("data_estimada_meta", "N/D")}')
                linhas.append(f'  Cenário otimista: {cenarios.get("otimista", {}).get("data_estimada_meta", "N/D")}')
            linhas.append('')

        # FIIs listados com alertas
        df_enriquecido = resultados.get('df_enriquecido')
        if df_enriquecido is not None and not df_enriquecido.empty:
            df_fiis = df_enriquecido[df_enriquecido['tipo'] == 'FII_listado'].copy()
            if not df_fiis.empty:
                linhas.append('FIIs LISTADOS COM AVALIAÇÃO:')
                for _, row in df_fiis.iterrows():
                    ticker = row.get('ticker', 'N/D')
                    dy = row.get('dy')
                    pvp = row.get('pvp')
                    renda = row.get('renda_mensal_projetada')
                    sinal = row.get('sinal_avaliacao', 'N/A')
                    linhas.append(
                        f'  {ticker}: DY={_fmt_pct(dy)}, P/VP={_fmt_num(pvp, 2)}, '
                        f'renda/mês=R${_fmt_num(renda)}, sinal={sinal}'
                    )
                linhas.append('')

            # Ações com tendência
            df_acoes = df_enriquecido[df_enriquecido['tipo'].isin(['acao', 'BDR'])].copy()
            if not df_acoes.empty:
                linhas.append('AÇÕES E BDRs COM TENDÊNCIA:')
                for _, row in df_acoes.iterrows():
                    ticker = row.get('ticker', 'N/D')
                    tendencia = row.get('sinal_tendencia', 'N/D')
                    pl = row.get('pl')
                    sinal = row.get('sinal_avaliacao', 'N/A')
                    linhas.append(
                        f'  {ticker}: tendência={tendencia}, P/L={_fmt_num(pl, 1)}x, sinal={sinal}'
                    )
                linhas.append('')

        return '\n'.join(linhas)

    def _chamar_grok(self, contexto: str) -> str:
        client = self._get_client()
        prompt = _PROMPT_CONSULTIVO.format(contexto=contexto)
        response = client.chat.completions.create(
            model='grok-3-mini',
            messages=[{'role': 'user', 'content': prompt}],
            temperature=0.3,
        )
        return response.choices[0].message.content or ''

    def _fallback_texto_estruturado(self, resultados: dict) -> str:
        """Fallback: usa o report.py existente se o Grok falhar."""
        from reporting.report import generate_report
        import io
        import contextlib

        # Redirecionar a escrita do report.py e capturar o conteúdo
        caminho = settings.STORAGE.get('relatorio', 'storage/relatorio_executivo.txt')
        generate_report(
            resultados.get('df_modelo'),
            df_enriquecido=resultados.get('df_enriquecido'),
            dict_renda=resultados.get('dict_renda', {}),
            dict_proj_patrimonio=resultados.get('dict_proj_patrimonio', {}),
            dict_proj_renda=resultados.get('dict_proj_renda', {}),
        )
        # Ler o que foi salvo
        try:
            with open(caminho, 'r', encoding='utf-8') as f:
                return f.read()
        except Exception:
            return '[Relatório não disponível — Grok falhou e fallback não pôde ser lido]'

    def _montar_relatorio(self, narrativa: str, mes_referencia: str = None) -> str:
        header = [
            '=' * 75,
            'RELATÓRIO EXECUTIVO ESTRATÉGICO - NEXUS FINANCEIRO',
            '=' * 75,
            f'Data de Geração: {datetime.now().strftime("%d/%m/%Y %H:%M:%S")}',
        ]
        if mes_referencia:
            header.append(f'Mês de Referência: {mes_referencia}')
        header.append('')
        return '\n'.join(header) + narrativa

    def _salvar(self, conteudo: str) -> str:
        import os
        caminho = settings.STORAGE.get('relatorio', 'storage/relatorio_executivo.txt')
        os.makedirs(os.path.dirname(caminho), exist_ok=True)
        with open(caminho, 'w', encoding='utf-8') as f:
            f.write(conteudo)
        return caminho


def _fmt_pct(v) -> str:
    try:
        return f'{float(v)*100:.1f}%' if v is not None else 'N/D'
    except Exception:
        return 'N/D'


def _fmt_num(v, decimais: int = 2) -> str:
    try:
        return f'{float(v):,.{decimais}f}' if v is not None else 'N/D'
    except Exception:
        return 'N/D'
