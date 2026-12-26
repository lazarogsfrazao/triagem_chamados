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
        +--> logs/execucao.log
        +--> triagem_chamados.xlsx
## Regras de triagem

- Chamados sem `id` ou `titulo` são enviados para quarentena.
- Categoria é inferida pelo conteúdo de título, descrição e categoria.
- Prioridade aceita variações como Alta, Média, Baixa, P1, P2 e P3.
- Status de atendimento considera o tempo desde a abertura.
