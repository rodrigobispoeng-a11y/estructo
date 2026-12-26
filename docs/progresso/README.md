# Diário de progresso (um arquivo por entrada)

Desde 12/11/2026 cada entrada do diário é um arquivo próprio nesta pasta, para que as frentes em paralelo não
disputem o topo de `docs/PROGRESSO.md` (cada merge reabria conflito nos outros PRs). `docs/PROGRESSO.md` fica como
arquivo histórico até essa data e não recebe entradas novas.

## Nome do arquivo

`AAAA-MM-DD-HHMM-<item>.md`, com a hora de Cuiabá, e o item do ROADMAP em minúsculas, sem espaços nem acentos
(pontos viram hífens). Exemplos: `2026-11-12-2350-s-3c-4.md`, `2026-11-13-0915-q-5g-ancoragem.md`.

A ordem alfabética dos nomes é a ordem cronológica. Para ler as últimas entradas:
`ls docs/progresso | sort | tail -5` (ou `Get-ChildItem docs\progresso | Sort-Object Name | Select-Object -Last 5`).

## Conteúdo

O mesmo de antes: começa com `## dd/mm/aaaa — <item>: <título>` e traz o que mudou, testes, revisão e pendências.
Itens `[validação]` terminam com `AGUARDA VALIDAÇÃO: ...`; a resposta do Eng. Rodrigo entra no mesmo arquivo, abaixo,
como `VALIDADO por Eng. Rodrigo em <data>: <decisão>`.

Corrigir uma entrada é editar o arquivo dela. Nunca editar arquivo de entrada de outra frente.
