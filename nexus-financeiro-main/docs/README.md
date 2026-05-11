# Patrimonial Control

Sistema simplificado para leitura e processamento de arquivos XPerformance do Google Drive.

## 📁 Estrutura

```
patrimonial_control/
├── main.py                          # Script principal
├── executar.bat                     # Atalho para execução
├── client_secrets.json              # Credenciais Google (não versionado)
├── mycreds.txt                      # Token de acesso (não versionado)
├── requirements.txt                 # Dependências
│
├── config/
│   └── settings.py                  # Configurações do sistema
│
├── data_sources/
│   ├── drive_reader.py              # Leitor do Google Drive
│   └── xperformance_parser.py       # Parser de PDFs XPerformance
│
├── storage/
│   └── ultimo_processado.json       # Rastreamento de processamento
│
└── temp/                            # Arquivos temporários (criado automaticamente)
```

## 🚀 Como Usar

### 1. Instalação

```bash
pip install -r requirements.txt
```

### 2. Execução

**Opção 1 - Duplo Clique:**
- Dê duplo clique em `executar.bat`

**Opção 2 - Terminal:**
```bash
python main.py
```

### 3. Primeira Execução

Na primeira vez, você precisará autenticar:
1. O sistema abrirá uma URL no navegador
2. Faça login com sua conta Google
3. Autorize o acesso ao Google Drive
4. Copie o código de verificação
5. Cole no terminal

## 📊 Funcionamento

O sistema:
1. ✅ Autentica com Google Drive
2. ✅ Busca o arquivo PDF mais recente da pasta XPerformance
3. ✅ Verifica se já foi processado anteriormente
4. ✅ Baixa o arquivo (se necessário)
5. ✅ Extrai tabelas usando Tabula/Camelot/PDFPlumber
6. ✅ Retorna DataFrames para processamento
7. ✅ Salva informações em `storage/ultimo_processado.json`

## 🔧 Configuração

Edite `config/settings.py` para ajustar:
- ID da pasta do Google Drive
- Ferramentas de extração
- Nível de logging
- Caminhos de storage

## 📝 Pasta XPerformance

ID da pasta configurado: `1qK8rjP3gQDvdchCdWwUfmPUjpYEKF7lc`

Link: https://drive.google.com/drive/folders/1qK8rjP3gQDvdchCdWwUfmPUjpYEKF7lc

## 🔄 Reprocessamento

Se o arquivo mais recente já foi processado, o sistema perguntará se deseja reprocessar.

## 📦 Próximos Passos

Esta é a base para:
- `processing/retorno_ativo.py`
- `processing/retorno_classe.py`
- `processing/consolidado.py`
- `dashboard/app.py`
