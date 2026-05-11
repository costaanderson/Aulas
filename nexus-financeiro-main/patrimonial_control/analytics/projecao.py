"""
Projeção sequencial das duas metas patrimoniais:
  Meta 1: R$500k em patrimônio
  Meta 2: R$4.000/mês em renda passiva de FIIs
"""

import logging
import pandas as pd
import numpy as np
from datetime import datetime
from dateutil.relativedelta import relativedelta
from config import settings


def _get_proj(key: str, default):
    return settings.PROJECTION.get(key, default)


def _calcular_aporte_historico(df_historico_classe: pd.DataFrame) -> float:
    """Calcula o aporte médio mensal a partir do histórico de classe."""
    if df_historico_classe is None or df_historico_classe.empty:
        return 0.0
    if 'Valor' not in df_historico_classe.columns or 'data_referencia' not in df_historico_classe.columns:
        return 0.0

    df = df_historico_classe.copy()
    df['data_referencia'] = pd.to_datetime(df['data_referencia'], errors='coerce')
    df = df.dropna(subset=['data_referencia', 'Valor'])
    df['Valor'] = pd.to_numeric(df['Valor'], errors='coerce')

    # Patrimônio total por mês
    mensal = df.groupby('data_referencia')['Valor'].sum().sort_index()
    if len(mensal) < 2:
        return 0.0

    # Aporte estimado = variação entre meses menos retorno esperado
    # Simplificação: variação bruta entre meses consecutivos
    variacoes = mensal.diff().dropna()
    # Aportes positivos apenas (saques não entram na projeção futura)
    aportes_positivos = variacoes[variacoes > 0]
    return float(aportes_positivos.mean()) if not aportes_positivos.empty else 0.0


def _simular(patrimonio_atual: float, retorno_mensal: float,
             aporte: float, meta: float, max_meses: int = 240) -> int:
    """Simula crescimento mês a mês. Retorna meses para atingir meta."""
    p = patrimonio_atual
    for mes in range(1, max_meses + 1):
        p = p * (1 + retorno_mensal) + aporte
        if p >= meta:
            return mes
    return max_meses  # não atingiu dentro do horizonte


def projetar_patrimonio(df_historico_classe: pd.DataFrame) -> dict:
    """
    Projeta o prazo para atingir a meta de patrimônio.

    Returns:
        dict com patrimonio_atual, retorno_medio_anual, aporte_mensal,
        aporte_fonte, meses_para_meta, data_estimada_meta,
        cenarios (conservador/base/otimista), erro (se houver)
    """
    logger = logging.getLogger(__name__)
    meta = _get_proj('meta_patrimonio', 500_000)

    resultado = {
        'patrimonio_atual': 0.0,
        'retorno_medio_anual': 0.0,
        'aporte_mensal': 0.0,
        'aporte_fonte': 'historico',
        'meses_para_meta': None,
        'data_estimada_meta': None,
        'cenarios': {},
        'erro': None,
    }

    if df_historico_classe is None or df_historico_classe.empty:
        resultado['erro'] = 'Histórico insuficiente para projeção confiável'
        return resultado

    df = df_historico_classe.copy()
    df['data_referencia'] = pd.to_datetime(df['data_referencia'], errors='coerce')
    df['Valor'] = pd.to_numeric(df.get('Valor', pd.Series()), errors='coerce')
    df = df.dropna(subset=['data_referencia', 'Valor'])

    mensal = df.groupby('data_referencia')['Valor'].sum().sort_index()

    if len(mensal) < 3:
        resultado['erro'] = 'Histórico insuficiente para projeção confiável'
        return resultado

    patrimonio_atual = float(mensal.iloc[-1])
    resultado['patrimonio_atual'] = patrimonio_atual

    # Retorno médio dos últimos 12 meses disponíveis
    serie_12m = mensal.tail(13)
    retornos = serie_12m.pct_change().dropna()
    retorno_mensal_medio = float(retornos.mean()) if not retornos.empty else 0.01
    resultado['retorno_medio_anual'] = retorno_mensal_medio * 12

    # Aporte: configurado ou calculado do histórico
    if 'aporte_mensal' in settings.PROJECTION:
        aporte = float(settings.PROJECTION['aporte_mensal'])
        resultado['aporte_fonte'] = 'configurado'
    else:
        aporte = _calcular_aporte_historico(df)
        resultado['aporte_fonte'] = 'historico'

    resultado['aporte_mensal'] = aporte

    # Cenários
    cenarios = {
        'conservador': (retorno_mensal_medio * 0.8, aporte),
        'base':        (retorno_mensal_medio,       aporte),
        'otimista':    (retorno_mensal_medio * 1.2,  aporte * 2),
    }

    for nome, (r, a) in cenarios.items():
        meses = _simular(patrimonio_atual, r, a, meta)
        data_est = datetime.now() + relativedelta(months=meses)
        resultado['cenarios'][nome] = {
            'meses_para_meta': meses,
            'data_estimada_meta': data_est.strftime('%m/%Y'),
        }

    # Base como resultado principal
    resultado['meses_para_meta'] = resultado['cenarios']['base']['meses_para_meta']
    resultado['data_estimada_meta'] = resultado['cenarios']['base']['data_estimada_meta']

    logger.info(
        f'projecao patrimônio: R${patrimonio_atual:,.0f} → R${meta:,.0f} '
        f'em ~{resultado["meses_para_meta"]} meses ({resultado["data_estimada_meta"]}) '
        f'@ {resultado["retorno_medio_anual"]*100:.1f}%/ano + R${aporte:,.0f}/mês'
    )
    return resultado


def projetar_renda_passiva(df_enriquecido: pd.DataFrame,
                           meta_renda_mensal: float = None) -> dict:
    """
    Calcula a renda passiva atual e o capital adicional necessário para a meta.

    Returns:
        dict com renda_atual_mensal, renda_meta_mensal, gap_renda,
        dy_medio_carteira, capital_necessario_adicional,
        alerta_concentracao, renda_por_tipo, erro (se houver)
    """
    logger = logging.getLogger(__name__)

    if meta_renda_mensal is None:
        meta_renda_mensal = _get_proj('meta_renda_mensal', 4_000)

    resultado = {
        'renda_atual_mensal': 0.0,
        'renda_meta_mensal': meta_renda_mensal,
        'gap_renda': meta_renda_mensal,
        'dy_medio_carteira': 0.0,
        'capital_necessario_adicional': 0.0,
        'alerta_concentracao': None,
        'renda_por_tipo': {},
        'erro': None,
    }

    if df_enriquecido is None or df_enriquecido.empty:
        resultado['erro'] = 'Sem dados de renda para projeção'
        return resultado

    df = df_enriquecido.copy()
    if 'renda_mensal_projetada' not in df.columns:
        resultado['erro'] = 'Sem dados de renda para projeção'
        return resultado

    df['renda_mensal_projetada'] = pd.to_numeric(df['renda_mensal_projetada'], errors='coerce').fillna(0)
    df['saldo'] = pd.to_numeric(df.get('saldo', 0), errors='coerce').fillna(0)

    renda_total = float(df['renda_mensal_projetada'].sum())
    resultado['renda_atual_mensal'] = renda_total

    # Breakdown por tipo
    for tipo in ['FII_listado', 'FII_fechado', 'acao', 'BDR']:
        sub = df[df['tipo'] == tipo]['renda_mensal_projetada'].sum()
        resultado['renda_por_tipo'][tipo] = float(sub)

    # DY médio ponderado por saldo (apenas ativos com renda e saldo)
    df_com_dy = df[(df['dy'].notna()) & (df['saldo'] > 0)].copy()
    df_com_dy['dy'] = pd.to_numeric(df_com_dy['dy'], errors='coerce')
    if not df_com_dy.empty:
        dy_medio = float(
            (df_com_dy['dy'] * df_com_dy['saldo']).sum() / df_com_dy['saldo'].sum()
        )
        resultado['dy_medio_carteira'] = dy_medio
    else:
        dy_medio = 0.0

    # Gap e capital necessário
    gap = max(0.0, meta_renda_mensal - renda_total)
    resultado['gap_renda'] = gap

    if dy_medio > 0 and gap > 0:
        resultado['capital_necessario_adicional'] = (gap * 12) / dy_medio
    else:
        resultado['capital_necessario_adicional'] = 0.0

    # Alerta de concentração
    if renda_total > 0:
        df_positivo = df[df['renda_mensal_projetada'] > 0].copy()
        df_positivo['pct'] = df_positivo['renda_mensal_projetada'] / renda_total
        top = df_positivo.nlargest(1, 'pct')
        if not top.empty and float(top['pct'].iloc[0]) > 0.30:
            tk_raw = top['ticker'].iloc[0]
            nome_raw = top['nome'].iloc[0] if 'nome' in top.columns else None
            tk = (tk_raw if tk_raw and str(tk_raw) != 'nan' else None) \
                 or (nome_raw if nome_raw and str(nome_raw) != 'nan' else 'desconhecido')
            pct = float(top['pct'].iloc[0]) * 100
            resultado['alerta_concentracao'] = f'{tk} representa {pct:.0f}% da renda total'

    if renda_total >= meta_renda_mensal:
        logger.info(f'projecao renda: META ATINGIDA — R${renda_total:,.0f}/mês >= R${meta_renda_mensal:,.0f}/mês')
    else:
        logger.info(
            f'projecao renda: R${renda_total:,.0f}/mês de R${meta_renda_mensal:,.0f}/mês '
            f'(gap R${gap:,.0f}/mês, capital adicional R${resultado["capital_necessario_adicional"]:,.0f})'
        )

    return resultado
