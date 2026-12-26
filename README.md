# Triagem de Chamados

Projeto de portfólio para padronizar, categorizar e exportar chamados técnicos.

## Estrutura

- `data/raw_chamados.csv`: entrada bruta.
- `data/tratado.csv`: saída processada.
- `logs/quarentena.csv`: registros inválidos.
- `logs/resumo.json`: indicadores da execução.
- `logs/execucao.log`: histórico da automação.
- `scripts/rodar_triagem.ps1`: execução no Windows.
- `triagem.py`: processamento em Python.
- `portfolio_triagem_chamados.xlsx`: relatório gerado em Excel.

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
py triagem.py
```

Parâmetros opcionais:

```powershell
py triagem.py --input .\data\raw_chamados.csv --data-dir .\data --logs-dir .\logs --excel .\portfolio_triagem_chamados.xlsx
```

## Regras de triagem

- Chamados sem `id` ou `titulo` são enviados para quarentena.
- Categoria é inferida pelo conteúdo de título, descrição e categoria.
- Prioridade aceita variações como Alta, Média, Baixa, P1, P2 e P3.
- Status de atendimento considera o tempo desde a abertura.
