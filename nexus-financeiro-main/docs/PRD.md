# Conteúdo final consolidado para o PRD.md
prd_final = """# PRD: Nexus Financeiro (Refatoração Agno Teams)

## 1. Visão Geral do Produto
O **Nexus Financeiro** é um ecossistema de inteligência artificial projetado para automatizar a gestão de investimentos de investidores autônomos. Através da orquestração de agentes especializados no framework **Agno**, o sistema elimina o trabalho manual de entrada de dados, transformando documentos brutos (PDFs de corretagem) em relatórios de rentabilidade e alocação estratégica de ativos.

* **Problema**: O investidor gasta tempo excessivo processando notas de corretagem manualmente para calcular preço médio e rentabilidade.
* **Contexto**: O projeto foca na autonomia e centralização de dados financeiros.

## 2. Objetivos e Metas (SMART)
* **Processamento Autônomo**: Reduzir em 100% a necessidade de upload manual de arquivos através da integração direta com o Google Drive.
* **Acurácia de Extração**: Alcançar 99% de precisão na extração de tickers e valores financeiros utilizando o modelo **Grok** via Agno.
* **Velocidade**: Gerar o relatório executivo final em menos de 45 segundos após a detecção do novo arquivo.

## 3. Público-Alvo
* **Investidor Autônomo (B2C)**: Pessoa física que opera em renda variável e precisa de agilidade na consolidação de sua carteira.
* **Gestor de Carteira Pessoal**: Usuário que já possui organização digital (Google Drive), mas carece de ferramentas de análise profunda.

## 4. Escopo e Não-Escopo
* **Escopo (MVP)**:
    * Leitura automática do PDF mais recente em pasta específica do Drive (ID: `1qK8rjP3gQDvdchCdWwUfmPUjpYEKF7lc`).
    * Extração estruturada de dados (Ticker, Qtd, Preço, Taxas).
    * Cálculo de rentabilidade e preço médio via scripts Python.
    * Geração de relatório executivo em PDF com insights consultivos.
* **Não-Escopo**:
    * Integração com APIs diretas de corretoras ou B3.
    * Suporte para notas de corretagem de criptomoedas.

## 5. Principais Funcionalidades
| Feature | Prioridade | Descrição | Critérios de Aceite |
| :--- | :---: | :--- | :--- |
| **Ingestão Drive** | Must-Have | Monitora a pasta e baixa o PDF mais recente. | Identificar exclusivamente o arquivo mais novo. |
| **Agente Analista** | Must-Have | Extrai dados brutos para JSON via Grok. | Validar Ticker, Qtd, Preço e Taxas. |
| **Agente Calculador** | Must-Have | Processa cálculos via Python (Pandas). | Precisão matemática em preço médio e rentabilidade. |
| **Agente Consultor** | Should-Have | Gera insights narrativos sobre a carteira. | Alertar sobre desenquadramento de meta. |

## 6. Histórias de Usuário
* **US01 (Ingestão)**: Como Investidor Autônomo, eu quero que o sistema identifique e recupere automaticamente o arquivo PDF mais recente no Drive.
* **US02 (Extração)**: Como Investidor Autônomo, eu quero que o Agente Analista converta dados do PDF em JSON estruturado via Grok.
* **US03 (Análise)**: Como Investidor Autônomo, eu quero que o Agente Calculador execute scripts Python para calcular minha rentabilidade.
* **US04 (Relatório)**: Como Investidor Autônomo, eu quero receber um relatório executivo em PDF com alertas de exposição.
* **US05 (Handoff)**: Como sistema, eu quero que a comunicação entre agentes seja fluida (Team Handoff).

## 7. Requisitos Técnicos
* **Framework**: Agno (Agno Teams).
* **LLM Engine**: Grok (X.AI).
* **Integração**: Google Drive API.
* **Processamento**: Python (Pandas/NumPy).

## 8. Requisitos Não-Funcionais
* **Segurança**: Chaves de API gerenciadas via `.env`.
* **Confiabilidade**: Logs de Handoff para auditoria e tratamento de rate limiting do Grok.

## 9. Métricas de Sucesso
* **Sucesso de Ingestão**: 100% de detecção correta.
* **Performance**: Processamento total < 45 segundos.

## 10. Riscos e Mitigações
* **Risco**: Instabilidade na API do Grok.
* **Mitigação**: Lógica de retry e contador de tokens.
"""

# Conteúdo final consolidado para o CLAUDE.md
claude_final = """# CLAUDE.md (Nexus Financeiro - Refatorado)

Este arquivo orienta o Claude Code ao trabalhar neste repositório seguindo a arquitetura Agno.

## Visão Geral do Projeto
**Nexus Financeiro** — Sistema autônomo de análise financeira com agentes.
* **Stack**: Agno Framework, Grok LLM, Python 3.10+, Pandas.

## Estrutura de Pastas
* `patrimonial_control/agents/`: Definição dos agentes (Analista, Calculador, Consultor).
* `patrimonial_control/tools/`: Ferramentas (Drive Reader, PDF Parser).
* `patrimonial_control/data/`: Armazenamento de CSVs e cache.

## Execução
```bash
python main.py              # Fluxo completo dos agentes
python main.py --debug      # Modo debug com logs de handoff