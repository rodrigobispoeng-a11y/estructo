## 15/12/2026 — IU.F108: árvore, título e propriedades depois do quadro do clique

Continuação do IU.F107 (Eng. Rodrigo, 14/12/2026: comandos ≤ 50 ms).

Com a planta em duas etapas (IU.F105), o `_apos_alteracao` da janela (árvore do edifício, título com «*», seletor de
pavimento, tabelas, painel de propriedades da seleção) espera o quadro do clique chegar à tela e roda logo depois dele
(`depois_de_pintar`; sem quadro, em 200 ms). Vários comandos no mesmo quadro: uma atualização só, com o estado do
último. Se a seleção mudou antes do quadro (clique seguinte, realce da IA), a atualização adiada não volta o painel
para a seleção da árvore. Sem as duas etapas (testes, `ESTRUCTO_PLANTA_DUAS_ETAPAS=0`), nada muda.

Medida (ui4d, nuvem, OBRA-7 LAZER, P50 até o 1º quadro, ramo × IU.F107 na mesma rodada): apagar viga 100 → 80 ms
(comando 59 → 41). O bloqueio logo depois do quadro (2ª etapa + árvore) soma o mesmo de antes.

Teste: `tests/test_arvore_depois_do_quadro_iu_f108.py` (oráculo: a árvore e o título do caminho de sempre).

Pendências: ainda antes do quadro, a seleção limpa pelo apagar (`_sincronizar_selecao_3d` ~6 ms), o domínio (~35 ms:
apagar 8, ajuste 11–18, histórico 11) e a pintura do 1º quadro (~38 ms, vigas vizinhas compridas refeitas).
