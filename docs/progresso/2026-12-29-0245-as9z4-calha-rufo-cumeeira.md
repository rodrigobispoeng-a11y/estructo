## 29/12/2026 — AS.9z4: calha, rufo e cumeeira escolhendo as águas da telha

Pedido do Eng. Rodrigo de 29/12/2026: criar as calhas, os rufos e as cumeeiras à mão, selecionando uma ou duas telhas.

- «Calha» e «Rufo ou cumeeira», no grupo «Calhas e rufos». Na planta, as águas aparecem pintadas; clica-se em uma ou duas, a peça aparece na borda dela, e «Criar» lança.
- A calha vai no ponto baixo (beiral ou encontro das águas) e o rufo ou a cumeeira, no alto (D-4135).
- Cada peça é uma macro: abre pela árvore, muda de valores e se apaga sozinha. O peso da calha vai às terças como antes.

Testes: `tests/test_arremates_da_agua_as9z4.py`: a calha à mão é igual à da macro da telha, só na água escolhida; comprimentos e massa da cumeeira à mão. Capturas e GIF:
`tools/bench/capturar_as9z4.py`.

Revisão, 1ª rodada: a peça mudava de água quando as terças eram refeitas com outro número, sumia sem aviso ao perder a borda, e a prancha lia os valores da telha. Corrigidos, com teste.

Pendente: rufo lateral, encontro com alvenaria e platibanda, contrarrufo e chapim.

AGUARDA VALIDAÇÃO: ok visual do Eng. Rodrigo na tela das calhas, dos rufos e das cumeeiras.
