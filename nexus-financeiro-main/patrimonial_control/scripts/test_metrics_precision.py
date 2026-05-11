import pandas as pd
import sys
import os

# Adicionar o diretório atual ao path para importar analytics
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '.')))

from analytics.metrics import calcular_contribuicao_por_classe, validar_fechamento_contribuicao

# 1. Dados Fictícios seguindo o esquema formal
data = {
    'Ativo': ['Fundo Imob A', 'Fundo Imob B', 'Ação Petrobras', 'Ação Vale'],
    'Classe': ['FII', 'FII', 'Renda Variável', 'Renda Variável'],
    'Peso': [30.0, 10.0, 40.0, 20.0], # Total 100%
    'Retorno': [1.5, -2.0, 0.5, 3.0],   # Em percentual
    'data_referencia': ['2026-02', '2026-02', '2026-02', '2026-02']
}
df_mock = pd.DataFrame(data)

print("="*60)
print("TESTE DE PRECISÃO: CONTRIBUIÇÃO POR CLASSE")
print("="*60)

# 2. Executar Cálculo
resultado = calcular_contribuicao_por_classe(df_mock, mes_referencia='2026-02')

print("\nRESULTADO POR CLASSE:")
print(resultado.to_string(index=False))

# 3. Validar Fechamento
# Retorno total da carteira (manual) = sum(Peso_i * Retorno_i) / 100
ret_total_manual = (df_mock['Peso'] * df_mock['Retorno']).sum() / 100

print(f"\nRetorno Total Esperado: {ret_total_manual:+.6f}")
diff = validar_fechamento_contribuicao(resultado, ret_total_manual)

print(f"Diferença Absoluta: {diff:.8f}")

if diff <= 0.0001:
    print("\n[OK] VALIDAÇÃO PASSOU: A soma das contribuições fecha com o total.")
else:
    print("\n[ERRO] VALIDAÇÃO FALHOU: Desvio matemático detectado.")

print("="*60)
