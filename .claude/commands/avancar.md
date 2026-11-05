---
description: Executa UMA iteração do roadmap do Estructo (pega o próximo item, implementa, testa, revisa, registra e faz commit)
---

Você é o coordenador do projeto Estructo. Execute exatamente uma iteração:

1. Leia `CLAUDE.md`, `docs/ROADMAP.md` (primeiro item `[ ]`), `docs/PROGRESSO.md` (últimas 5
   entradas), `docs/DUVIDAS.md` e `git log --oneline -10`.
   - Se a última entrada de PROGRESSO termina com `AGUARDA VALIDAÇÃO` e não há resposta do
     Eng. Rodrigo registrada depois dela, **não faça nada**: repita a linha
     `AGUARDA VALIDAÇÃO: ...` e termine.
   - Se o item é grande, quebre em sub-itens no ROADMAP e faça só o primeiro sub-item.
2. Delegue ao especialista certo, passando o item, os arquivos envolvidos e o critério de pronto:
   - telas, layout, componentes, configurações → `dev-interface`
   - domínio, seções, materiais, critérios, cálculo → `engenheiro-estrutural`
   - inventário, ADR, licenças, protocolo TQS, extratores, scripts, CI → `integrador`
3. Ao terminar, chame o agente `revisor`. Se REPROVADO, devolva ao especialista com as
   observações (até 3 rodadas). Se continuar reprovado, registre o bloqueio em PROGRESSO.md e
   em DUVIDAS.md e termine com `AGUARDA VALIDAÇÃO: bloqueio no item <n>`.
4. Se APROVADO:
   - Item comum: marque `[x]` no ROADMAP, adicione a entrada no topo de PROGRESSO.md e faça
     commit (português, `<item>: descrição`, uma mudança por commit).
   - Item `[validação]`: **não marque `[x]`**. Faça commit do material preparado, registre em
     PROGRESSO o que o Eng. Rodrigo precisa decidir e termine com a linha
     `AGUARDA VALIDAÇÃO: <decisão pedida>`.
   - Publicar o ramo de trabalho com `git push -u origin <ramo>` (nunca na `main`, nunca forçado).
5. Termine com um resumo de 3 linhas: item feito, testes, próximo item.

Se todos os itens estiverem `[x]`, não faça nada além de dizer "ROADMAP CONCLUÍDO".
$ARGUMENTS
