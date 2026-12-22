## 21/12/2026 — IU.F159: o 3D em dia logo que o fundo termina

Frente do modelador (continuação do IU.F158). Fila do HANDOFF B, item 1: o apagar viga do LAZER ainda desenhava o 3D
duas vezes no notebook (o recorte e as malhas passavam dos 0,3 s que o quadro espera).

**Medida (nuvem, OBRA-7 importada do TQS, LAZER, janela real com xvfb, `medir_modelador.py FUNDO3D=1`):** a diferença
entra no 3D ~120 ms depois do comando (espera a 2ª etapa da planta, IU.F148) e leva ~16 ms; o recorte começa ~165 ms,
leva ~115 ms de parede (~35 ms de CPU, o resto é a vez da linha da tela) e acaba ~285 ms; as malhas (5 lotes, 323
prismas) levam ~5 ms. Mas o recorte chegava à tela ~375 ms e as malhas ~490 ms: o relógio que colhe o fundo
(`_relogio_malhas`) guardava o último intervalo usado, e depois de colher mais de 4 lotes ficava em 100 ms, também
para o recorte do comando seguinte. Os marcadores da consistência chegam ~460 ms (conferência adiada 250 ms, MS.5d).

**O que mudou:** `Vista3D._intervalo_do_fundo` escolhe o intervalo em cada partida do relógio (também na de
`desenhar`): 100 ms só com a cena sendo montada ou mais de `MUITOS_LOTES_NO_FUNDO` = 16 lotes à espera (abrir o 3D,
trocar o estilo), senão 15 ms.

**Provas:** `tests/test_3d_relogio_do_fundo_iu_f159.py` (falha na main, passa no ramo); os 80 arquivos de teste do 3D
passam.

**Medida (nuvem, A = main 50a8d4e × B, A/B/A/B, n=8):** 3D em dia (malhas na tela) mover pilar e Ctrl+Z/Y 399–425 →
303–339 ms; mover viga e apagar viga ~310 nos dois nesta ordem de séries (na 1ª rodada só com o apagar viga, vindo dele
mesmo com 5 lotes, 487 → 324). Render por comando igual (1; 2 no apagar viga). O 2º Render do apagar viga é o dos
marcadores da consistência (ocorrências novas, ~0,46 s, com a tela parada), não o do fundo: também na main. «depois»
do mover pilar 70–74 → 78–84 ms: é o Render por software da nuvem (llvmpipe, ~60–110 ms) caindo mais cedo; no
notebook o Render é ~1 ms de CPU. Total e 1º quadro iguais.

**Recorte do apagar viga (`recorte_apagar_viga.py`, sem tela):** 6 elementos afetados, 502 prismas alvos (463 de
pilares: o pilar vizinho é recortado na altura toda, todos os lances), 29 ms; sem os pilares, 17 ms. Recortar só os
lances perto da mudança pede as emendas dos lances que ficam (`marcar_emendas`): fica na fila.

**Pendência:** medida no notebook (GPU).
