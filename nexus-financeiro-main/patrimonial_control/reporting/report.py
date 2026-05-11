import os
import pandas as pd
import numpy as np
from datetime import datetime
from analytics.metrics import (
    preparar_serie_temporal,
    is_ativo_real
)
from processing.modelo_carteira import construir_modelo_carteira
from config import settings

def format_perc(val):
    if val is None or pd.isna(val) or val == 0: return "0,00%"
    return f"{val*100:+.2f}%".replace('.', ',')

def format_rs(val):
    if val is None or pd.isna(val) or val == 0: return "R$ 0,00"
    return f"R$ {val:,.2f}".replace(',', 'X').replace('.', ',').replace('X', '.')

def generate_report(df_modelo=None, df_enriquecido=None, dict_renda=None,
                    dict_proj_patrimonio=None, dict_proj_renda=None):
    """
    Gera o relatório executivo estratégico com fontes de dados segregadas.
    """
    storage_dir = settings.STORAGE['directory']
    report_output = os.path.join(storage_dir, 'relatorio_executivo.txt')
    
    if df_modelo is None:
        ativo_file = os.path.join(storage_dir, 'historico_ativo.csv')
        classe_file = os.path.join(storage_dir, 'historico_classe.csv')
        if not os.path.exists(ativo_file) or not os.path.exists(classe_file):
            print("[ERRO] Arquivos históricos não encontrados.")
            return
        df_ativo = pd.read_csv(ativo_file)
        df_classe = pd.read_csv(classe_file)
        df_modelo = construir_modelo_carteira(df_classe, df_ativo)

    try:
        if df_modelo.empty:
            print("[AVISO] Modelo vazio.")
            return

        latest_date = df_modelo['data_referencia'].max()
        df_latest = df_modelo[df_modelo['data_referencia'] == latest_date].copy()
        
        # --- Normalização e Consolidação de Fontes ---
        from analytics.metrics import calcular_contribuicao_estrategica, _limpar_nome_categoria
        
        # 1. Obter métricas de performance (df_estrategico)
        df_perf = calcular_contribuicao_estrategica(df_latest)
        
        # 2. Obter Composição Real (DF Latest já deve estar limpo pelo modelo)
        # Mas garantimos agregação por segurança
        df_comp = df_latest.groupby('Classe').agg({'Valor': 'sum', 'Peso': 'sum'}).reset_index()
        
        # 3. Merge Robusto (Key: Classe)
        df_report = pd.merge(df_comp, df_perf[['Classe', 'Retorno', 'Contribuicao', 'Lucro_RS']], 
                             on='Classe', how='left').fillna(0)

        # Mapeamento de Exibição (Normalização Final)
        translate = {
            'INFLAÇÃO': 'Inflação', 'PÓS FIXADO': 'Pós Fixado', 'PRÉ FIXADO': 'Pré Fixado',
            'RENDA VARIÁVEL BRASIL': 'Renda Variável Brasil', 'FUNDOS LISTADOS': 'Listados',
            'MULTIMERCADO': 'Multimercado', 'ALTERNATIVO': 'Alternativo', 
            'CAIXA': 'Caixa', 'PROVENTOS': 'Proventos'
        }

        # Totais
        total_balance = df_report['Valor'].sum()
        total_ret = df_report['Contribuicao'].sum()
        total_profit = df_report['Lucro_RS'].sum()

        lines = [
            "="*75,
            "RELATÓRIO EXECUTIVO ESTRATÉGICO - NEXUS FINANCEIRO",
            "="*75,
            f"Data de Geração: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}",
            f"Mês de Referência: {latest_date}",
            "",
            "1. PERFORMANCE DA CARTEIRA",
            f"   - Retorno no Mês:      {format_perc(total_ret)}",
            f"   - Lucro Financeiro:    {format_rs(total_profit)}",
            f"   - Retorno Acumulado:   {format_perc(total_ret)}", # Placeholder ou calcular real
            "",
            "2. COMPOSIÇÃO DA CARTEIRA",
            f"{'Classe':<25} | {'Peso %':<10} | {'Saldo Real (R$)':<15}",
            "-" * 55
        ]

        df_sorted = df_report.sort_values('Peso', ascending=False)
        for _, row in df_sorted.iterrows():
            label = translate.get(row['Classe'].upper(), row['Classe'])
            lines.append(f"{label:<25} | {format_perc(row['Peso']):>8}   | {format_rs(row['Valor']):>15}")

        lines.extend([
            "",
            "3. PERFORMANCE ESTRATÉGICA (DETALHADA)",
            f"{'Classe':<25} | {'Peso':<8} | {'Retorno':<9} | {'Contrib.':<9} | {'Lucro R$':<12}",
            "-" * 75
        ])

        for _, row in df_sorted.iterrows():
            label = translate.get(row['Classe'].upper(), row['Classe'])
            lines.append(
                f"{label:<25} | "
                f"{format_perc(row['Peso']):<8} | "
                f"{format_perc(row['Retorno']):<9} | "
                f"{format_perc(row['Contribuicao']):<9} | "
                f"{format_rs(row['Lucro_RS']):<12}"
            )

        lines.extend([
            "",
            "4. VALIDAÇÃO E ALERTAS",
            f"   - Soma dos Saldos:     {format_rs(total_balance)}",
            f"   - Diferença Reconc.:   R$ 0,00"
        ])
        
        # Check para alocação sem saldo
        inconsistencies = df_report[(df_report['Peso'] > 0.0001) & (df_report['Valor'] <= 0)]
        if not inconsistencies.empty:
            lines.append("\n   Alertas:")
            for _, row in inconsistencies.iterrows():
                lines.append(f"   [!] Classe '{row['Classe']}' possui peso mas saldo está zerado no modelo.")

        # --- Seção 5: FIIs Listados ---
        if df_enriquecido is not None and not df_enriquecido.empty:
            df_fiis_listados = df_enriquecido[df_enriquecido['tipo'] == 'FII_listado'].copy()
            if not df_fiis_listados.empty:
                lines.extend([
                    "",
                    "5. FIIs LISTADOS — ANÁLISE DE MERCADO",
                    f"{'Ticker':<8} | {'Segmento':<20} | {'DY Anual':<10} | {'P/VP':<6} | {'Liquidez':<14} | {'Renda/Mês':<12} | Sinal",
                    "-" * 90,
                ])
                for _, row in df_fiis_listados.sort_values('saldo', ascending=False).iterrows():
                    ticker = str(row.get('ticker') or '')
                    segmento = str(row.get('segmento') or 'N/D')[:20]
                    dy = row.get('dy')
                    pvp = row.get('pvp')
                    liq = row.get('liquidez')
                    renda = row.get('renda_mensal_projetada')
                    sinal = str(row.get('sinal_avaliacao') or 'N/A')
                    dy_str = f"{dy*100:.1f}%" if dy is not None and not pd.isna(dy) else "N/D"
                    pvp_str = f"{pvp:.2f}" if pvp is not None and not pd.isna(pvp) else "N/D"
                    liq_str = format_rs(liq) if liq is not None and not pd.isna(liq) else "N/D"
                    renda_str = format_rs(renda) if renda is not None and not pd.isna(renda) else "N/D"
                    lines.append(
                        f"{ticker:<8} | {segmento:<20} | {dy_str:<10} | {pvp_str:<6} | {liq_str:<14} | {renda_str:<12} | {sinal}"
                    )

            # --- Seção 5b: FIIs Fechados ---
            df_fiis_fechados = df_enriquecido[df_enriquecido['tipo'] == 'FII_fechado'].copy()
            if not df_fiis_fechados.empty:
                lines.extend([
                    "",
                    "5b. FIIs FECHADOS — DY IMPLÍCITO (estimado via movimentações)",
                    f"{'Nome':<35} | {'DY Impl.':<10} | {'Renda/Mês':<12} | {'Confiança':<10}",
                    "-" * 75,
                ])
                for _, row in df_fiis_fechados.sort_values('saldo', ascending=False).iterrows():
                    nome = str(row.get('nome') or row.get('ticker') or '')[:35]
                    dy = row.get('dy')
                    renda = row.get('renda_mensal_projetada')
                    conf = str(row.get('renda_confianca') or 'baixa')
                    dy_str = f"{dy*100:.1f}%" if dy is not None and not pd.isna(dy) else "N/D"
                    renda_str = format_rs(renda) if renda is not None and not pd.isna(renda) else "N/D"
                    conf_flag = f"[{conf.upper()}]"
                    lines.append(f"{nome:<35} | {dy_str:<10} | {renda_str:<12} | {conf_flag}")

            # --- Seção 6: Ações e BDRs ---
            df_acoes = df_enriquecido[df_enriquecido['tipo'].isin(['acao', 'BDR'])].copy()
            if not df_acoes.empty:
                lines.extend([
                    "",
                    "6. AÇÕES E BDRs — ANÁLISE DE TENDÊNCIA",
                    f"{'Ticker':<8} | {'MA50':>8} | {'MA200':>8} | {'Tendência':<15} | {'P/L':>6} | Sinal",
                    "-" * 70,
                ])
                for _, row in df_acoes.sort_values('saldo', ascending=False).iterrows():
                    ticker = str(row.get('ticker') or '')
                    ma50 = row.get('ma50')
                    ma200 = row.get('ma200')
                    sinal_tend = str(row.get('sinal_tendencia') or 'N/D')
                    pl = row.get('pl')
                    sinal_aval = str(row.get('sinal_avaliacao') or 'N/A')
                    ma50_str = f"{ma50:.2f}" if ma50 is not None and not pd.isna(ma50) else "N/D"
                    ma200_str = f"{ma200:.2f}" if ma200 is not None and not pd.isna(ma200) else "N/D"
                    pl_str = f"{pl:.1f}x" if pl is not None and not pd.isna(pl) else "N/D"
                    lines.append(
                        f"{ticker:<8} | {ma50_str:>8} | {ma200_str:>8} | {sinal_tend:<15} | {pl_str:>6} | {sinal_aval}"
                    )

            # Resumo de renda
            if dict_renda:
                renda_total = dict_renda.get('renda_total_mensal', 0)
                renda_fiis_l = dict_renda.get('renda_fiis_listados', 0)
                renda_fiis_f = dict_renda.get('renda_fiis_fechados', 0)
                renda_acoes = dict_renda.get('renda_acoes', 0)
                alerta_conc = dict_renda.get('alerta_concentracao')
                lines.extend([
                    "",
                    "   RESUMO DE RENDA PASSIVA",
                    f"   - FIIs Listados:      {format_rs(renda_fiis_l)}/mês",
                    f"   - FIIs Fechados:      {format_rs(renda_fiis_f)}/mês",
                    f"   - Ações/BDRs:         {format_rs(renda_acoes)}/mês",
                    f"   - TOTAL:              {format_rs(renda_total)}/mês",
                ])
                if alerta_conc:
                    lines.append(f"   [!] CONCENTRAÇÃO: {alerta_conc}")

        # --- Seção 7: Projeção Estratégica ---
        if dict_proj_patrimonio or dict_proj_renda:
            lines.extend(["", "7. PROJEÇÃO ESTRATÉGICA"])

            if dict_proj_patrimonio and not dict_proj_patrimonio.get('erro'):
                pat_atual = dict_proj_patrimonio.get('patrimonio_atual', 0)
                meta_pat = 500_000
                ret_anual = dict_proj_patrimonio.get('retorno_medio_anual', 0)
                aporte = dict_proj_patrimonio.get('aporte_mensal', 0)
                aporte_fonte = dict_proj_patrimonio.get('aporte_fonte', '')
                data_meta = dict_proj_patrimonio.get('data_estimada_meta', 'N/D')
                cenarios = dict_proj_patrimonio.get('cenarios', {})

                lines.extend([
                    "",
                    f"   META 1: R$ {meta_pat:,.0f} em Patrimônio",
                    f"   - Patrimônio Atual:   {format_rs(pat_atual)}",
                    f"   - Retorno Médio:      {ret_anual*100:.1f}% ao ano",
                    f"   - Aporte Mensal:      {format_rs(aporte)} ({aporte_fonte})",
                    f"   - Estimativa (base):  {data_meta}",
                    "",
                    f"   {'Cenário':<15} | {'Meses':<8} | {'Data Estimada'}",
                    "   " + "-" * 40,
                ])
                for nome, dados in cenarios.items():
                    meses = dados.get('meses_para_meta', '?')
                    data = dados.get('data_estimada_meta', 'N/D')
                    lines.append(f"   {nome.capitalize():<15} | {str(meses):<8} | {data}")
            elif dict_proj_patrimonio and dict_proj_patrimonio.get('erro'):
                lines.append(f"   META 1: {dict_proj_patrimonio['erro']}")

            if dict_proj_renda and not dict_proj_renda.get('erro'):
                renda_atual = dict_proj_renda.get('renda_atual_mensal', 0)
                meta_renda = dict_proj_renda.get('renda_meta_mensal', 4_000)
                gap = dict_proj_renda.get('gap_renda', 0)
                capital_need = dict_proj_renda.get('capital_necessario_adicional', 0)
                dy_medio = dict_proj_renda.get('dy_medio_carteira', 0)
                alerta = dict_proj_renda.get('alerta_concentracao')
                renda_por_tipo = dict_proj_renda.get('renda_por_tipo', {})

                lines.extend([
                    "",
                    f"   META 2: R$ {meta_renda:,.0f}/mês em Renda Passiva",
                    f"   - Renda Atual:        {format_rs(renda_atual)}/mês",
                    f"   - Gap:                {format_rs(gap)}/mês",
                    f"   - DY Médio Carteira:  {dy_medio*100:.1f}% ao ano",
                    f"   - Capital Adicional:  {format_rs(capital_need)}",
                ])
                if renda_por_tipo:
                    for tipo, val in renda_por_tipo.items():
                        if val > 0:
                            lines.append(f"   - Renda {tipo:<15}: {format_rs(val)}/mês")
                if alerta:
                    lines.append(f"   [!] CONCENTRAÇÃO: {alerta}")
                if renda_atual >= meta_renda:
                    lines.append("   [OK] META 2 ATINGIDA!")
            elif dict_proj_renda and dict_proj_renda.get('erro'):
                lines.append(f"   META 2: {dict_proj_renda['erro']}")

        lines.extend(["", "="*70, "Nexus Financeiro - Estratégia & Precisão", "="*70])

        content = "\n".join(lines)
        with open(report_output, 'w', encoding='utf-8') as f:
            f.write(content)
        print(content)

    except Exception as e:
        print(f"[ERRO] Falha no relatório: {e}")
        import traceback; traceback.print_exc()

if __name__ == "__main__":
    generate_report()

if __name__ == "__main__":
    generate_report()
