## 14/12/2026 — IU.F87: Mover como o TQS (redesenho adiado)

Pedido do Eng. Rodrigo (14/12/2026 03h09 UTC): «com a tela parada, mover ou modificar um objeto só altera aquele
objeto, o entorno fica estático; o desenho inteiro só é atualizado quando a tela é movida (pan ou scroll)».

O que mudou:
- `estructo_ui/planta/adiado.py` (`RedesenhoAdiadoMixin` da `VistaPlanta`): no Mover, uma cópia idêntica dos itens
  do elemento (`CopiaDosItens`, camada transitória) segue o cursor no lugar dos contornos tracejados; no clique final,
  o comando de domínio de sempre muda o modelo e a planta só desloca os itens movidos, deixa a origem em linha
  pontilhada e translada as figuras deles (snaps e caixas); o resto da planta fica como estava.
- Zoom, arrasto, Enquadrar (`VistaDesenho2D`) e troca de pavimento refazem a planta inteira; desfazer, refazer e os
  demais comandos seguem pelo redesenho de sempre, que tira os pontilhados (os itens deslocados ficam «sujos»).

Medida (OBRA-7, nuvem, xvfb, `vista.aplicar` do mover pilar + pintura): TÉRREO 123 → 11 ms, GARAGEM 111 → 15 ms,
TIPO-01 111 → 11 ms (P50); o redesenho no zoom seguinte leva 89–105 ms.

Teste: `tests/test_redesenho_adiado_iu_f87.py` (cópia no cursor, só o elemento anda, pontilhado, zoom refaz igual a
`figuras_da_planta` do zero, desfazer devolve, troca de pavimento, Esc). Suíte da planta (71 arquivos) passa.

Pendente (mesma thread): pré-seleção como o TQS (quadrado branco no pilar, caixa tracejada no título, brilho no
trecho e na ponta da viga). Articulação em trecho: thread própria.
