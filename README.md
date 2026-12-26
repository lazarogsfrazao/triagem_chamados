# Triagem de Chamados

Este projeto transforma planilhas manuais de chamados técnicos em dados padronizados, classificados e auditáveis, reduzindo erros e agilizando a priorização do atendimento.

## Arquitetura

```text
data/raw_chamados.csv
        |
        v
triagem.py
        |
        +--> data/tratado.csv
        +--> logs/quarentena.csv
        +--> logs/resumo.json
        +--> triagem_chamados.xlsx
```

O projeto usa apenas a biblioteca padrão do Python. O código separa chamados válidos, envia registros incompletos para quarentena e gera dados tabulares e um relatório em Excel.

## Requisitos

- Windows 11
- Python 3.10 ou superior
- PowerShell

## Execução

Abra o PowerShell na raiz do projeto e execute:

```powershell
.\scripts\rodar_triagem.ps1
```

O script usa apenas a biblioteca padrão do Python e gera todos os artefatos.

## Execução direta

```powershell
python .\triagem.py
```

Parâmetros opcionais:

```powershell
py triagem.py --input .\data\raw_chamados.csv --data-dir .\data --logs-dir .\logs --excel .\triagem_chamados.xlsx
```

## Regras de triagem

- Chamados sem `id` ou `titulo` são enviados para quarentena.
- Categoria é inferida pelo conteúdo de título, descrição e categoria.
- Prioridade aceita variações como Alta, Média, Baixa, P1, P2 e P3.
- Status de atendimento considera o tempo desde a abertura.
