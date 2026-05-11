Este arquivo fornece orientações ao Claude Code (claude.ai/code) ao trabalhar com o repositório do Nexus Financeiro, garantindo conformidade com a arquitetura de agentes Agno.
Visão Geral do Projeto

Nexus Financeiro — Sistema autônomo de ingestão e análise financeira baseado em agentes. O sistema monitora o Google Drive, extrai dados de notas de corretagem (PDF) e gera relatórios consultivos.

    Objetivo: Automatizar o acompanhamento rumo a R500kdepatrimo^nioerendapassivadeR4k/mês.

    Core Stack: Agno Framework (Agno Teams), Grok LLM (X.AI), Python 3.10+, Pandas.

Estrutura do Repositório

O código ativo reside em patrimonial_control/.

    agents/: 4 agentes do pipeline (AgenteIngestao, AgenteAnalista, AgenteCalculador, AgenteConsultor).
    models/: Schema Pydantic (RelatorioAnalista) para validação do output do AgenteAnalista.
    data_sources/: DriveReader, FiisMarket, AcoesMarket, PositionParser (fallback).
    processing/: enriquecimento.py, consolidado.py, modelo_carteira.py.
    analytics/: avaliacao.py, projecao.py.
    storage/: histórico CSV e relatorio_executivo.txt.

Execução do Pipeline

A execução é mensal (1x/mês ao receber nova nota XPerformance):
Bash

# Executa o ciclo completo: Ingestão -> Analista -> Calculador -> Consultor
python main.py

# Parâmetros
python main.py --reprocess    # Força reprocessamento mesmo se já processado
python main.py --debug        # Logs detalhados

Dependências Principais
Bash

pip install agno pydantic openai pandas pydrive2 pdfplumber yfinance python-dotenv

Arquitetura de Agentes (Sequencial)

    AgenteIngestao: Autentica no Drive, detecta arquivo novo via dedup (ultimo_processado.json), baixa PDF.
    AgenteAnalista: Extrai texto do PDF via pdfplumber, envia ao Grok (grok-3-mini) zero-shot, valida com Pydantic. Fallback automático para PositionParser regex se o Grok falhar.
    AgenteCalculador: Converte RelatorioAnalista para DataFrames, executa enriquecimento (yfinance), avaliação e projeção das duas metas.
    AgenteConsultor: Gera narrativa consultiva em português via Grok com contexto dos resultados calculados. Fallback para report.py estruturado se o Grok falhar.

Decisões de Design (Padrões do Projeto)

    Prompt Engineering: Os prompts dos agentes devem focar em extração zero-shot para suportar mudanças de layout da XP sem alteração de código.

    Dedup Guard: O sistema usa o arquivo ultimo_processado.json para evitar duplicidade de lançamentos no histórico.

    Tratamento de Ruído: Utilizar o dicionário RUIDO_LABELS para filtrar cabeçalhos e rodapés de PDFs durante a extração.

    Segurança: Todas as chaves (Grok, Google Cloud) devem estar no .env. O arquivo client_secrets.json é obrigatório para o Google Drive.

Roadmap de Desenvolvimento

    [ ] Integrar data_sources/fiis_market.py para enriquecimento via Fundamentus.

    [ ] Implementar o Agente de Avaliação (Barsi-style) para análise de DY e P/VP.

    [ ] Migrar logs de texto simples para um banco de dados Supabase (Planejado).

Sugestões para Aprimorar o Projeto:

    Consistência de Dados: Recomendo implementar uma ferramenta de validação de esquema (Pydantic) para o JSON gerado pelo Agente Analista. Isso garante que o Agente Calculador nunca receba dados malformados.

    Fallback de LLM: Como você está usando a API gratuita do Grok, adicione no código do Agno um fallback_model (como um GPT-4o-mini ou Claude-3-Haiku) para garantir que o pipeline não pare em caso de rate limit.

    Memória de Curto Prazo: Utilize a funcionalidade de Session Storage do Agno para que o Agente Consultor possa comparar o relatório de hoje com o relatório da semana anterior, gerando insights de variação (ex: "Seu patrimônio cresceu 2% desde a última nota").