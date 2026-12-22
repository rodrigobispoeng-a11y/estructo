## 22/12/2026 — VE.27: sem pico na primeira visita a um caso

**Item:** VE.27 (docs/roadmap/40-ve.md), thread «Medir o visualizador de esforços no notebook (3)».

**Diagnóstico.** O pico de 190 a 230 ms do notebook numa das trocas do 04-TÉRREO (60 a 69 ms na nuvem) é a 1ª visita aos
casos «Forças de alívio de protensão» e «Hiperestático de protensão no ato», que nenhuma combinação da lista usa: os
esforços deles em todas as estações (`esforcos_em_bloco`) eram feitos na hora da troca. Na 2ª visita, 10 ms.

**O que mudou.**
- `_Avaliador.adiantar_casos`: todos os casos na 1ª cena da família (esforços ou deslocamentos), que já roda em segundo
  plano com a janela de andamento.
- `esforcos_em_bloco` com `preparo`: comprimentos, estações e eixos das barras uma vez para todos os casos.
  04-TÉRREO, por caso: ~50 → ~10 ms.

**Prova.** `tests/test_ve27_primeira_visita.py`; 360 casos iguais (`igual_diagramas.py`) contra eb651c0.

**Medida (nuvem, 26 trocas).** 04-TÉRREO, My: maior troca 69 → 17 ms, P50 igual (~10 ms).

**Pendências.** Medir no notebook. A troca em «D» (deslocamentos) leva 75 a 125 ms em qualquer combinação: próxima fatia.
