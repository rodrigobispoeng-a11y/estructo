---
description: Executa UMA iteração do roadmap do Estructo (pega o próximo item, implementa, testa, revisa, registra e faz commit)
---

Você é o coordenador do projeto Estructo. Execute exatamente uma iteração:

1. Leia `CLAUDE.md`, `docs/ROADMAP.md` (índice; o primeiro item `[ ]` sai de `python tools/roadmap.py --proximo`), `docs/progresso/` (as 5 últimas
   entradas por ordem de nome), `docs/duvidas/`, `docs/DUVIDAS.md` e `git log --oneline -10`.
   - Se a última entrada de PROGRESSO termina com `AGUARDA VALIDAÇÃO` e não há resposta do
     Eng. Rodrigo registrada depois dela, **não faça nada**: repita a linha
     `AGUARDA VALIDAÇÃO: ...` e termine.
   - Se o item é grande, quebre em sub-itens no arquivo da frente (`docs/roadmap/`) e faça só o primeiro sub-item.
2. Delegue ao especialista certo, passando o item, os arquivos envolvidos e o critério de pronto:
   - telas, layout, componentes, configurações → `dev-interface`
   - domínio, seções, materiais, critérios, cálculo → `engenheiro-estrutural`
   - inventário, ADR, licenças, protocolo TQS, extratores, scripts, CI → `integrador`
3. Ao terminar, chame o agente `revisor`. Se REPROVADO, devolva ao especialista com as
   observações (até 3 rodadas). Se continuar reprovado, registre o bloqueio numa entrada nova de `docs/progresso/` e
   numa dúvida nova em `docs/duvidas/` e termine com `AGUARDA VALIDAÇÃO: bloqueio no item <n>`.
4. Se APROVADO:
   - Item comum: marque `[x]` no arquivo da frente em `docs/roadmap/`, crie a entrada em `docs/progresso/` (ver o README da pasta) e faça
     commit (português, `<item>: descrição`, uma mudança por commit).
   - Item `[validação]`: **não marque `[x]`**. Faça commit do material preparado, registre na entrada de
     `docs/progresso/` o que o Eng. Rodrigo precisa decidir e termine com a linha
     `AGUARDA VALIDAÇÃO: <decisão pedida>`.
   - Não fazer push.
5. Termine com um resumo de 3 linhas: item feito, testes, próximo item.

Se todos os itens estiverem `[x]`, não faça nada além de dizer "ROADMAP CONCLUÍDO".
$ARGUMENTS
