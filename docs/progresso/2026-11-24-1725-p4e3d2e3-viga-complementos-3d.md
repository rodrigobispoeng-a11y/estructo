# 24/11/2026 17h25 UTC — P.4e3d2e3: viga com dobradas, grampos e furos no 3D

Frente «Detalhe de armadura em 3D», fatia 5c (PR #611, rascunho).

- `colisao/viga_3d.py`: as peças que o 3D da viga ainda deixava de fora (só aviso) entram no lugar real:
  dobradas de suspensão (no plano do corte do arranjo), dobradas da cortante (no plano vertical mais folgado),
  grampos de suspensão (abraçam as barras de canto como estribo aberto), grampos de ancoragem (apoiados na 1ª
  camada, contato declarado) e o reforço dos furos (estribos dos banzos, barras nos cantos e no meio, estribos de
  suspensão; o concreto em 4 blocos em volta do furo). Hipóteses e achados na D-554, itens 16 a 20.
- Testes com oráculo à mão: `tests/test_armadura_3d_viga_complementos.py` (5 casos).
- Capturas: `docs/capturas/P.4e3d2e3-{furo,furo_c,grampo,dobsusp,cortante,ancoragem}.png`.
- Junto (pedido do Eng. Rodrigo, «a janela de ferros em 3D não está abrindo»): janela filha do editor modal
  (e10f702), detalhe com dobradas da cortante (f3671a3) e os 8 pilares do edifício-modelo com estribos dentro da
  fundação, que o documento não gravava (cff8bb2). Conferidos os 73 documentos do edifício-modelo: todos abrem.

Pendências: achados da D-554 (itens 7, 12 a 14, 17, 18 e 20) aguardam o Eng. Rodrigo; cortina sem detalhe no
editor (P.4e3d2e4); ok visual do PR #611.
