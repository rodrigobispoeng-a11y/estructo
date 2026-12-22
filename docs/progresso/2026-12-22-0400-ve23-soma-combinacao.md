# 22/12/2026 04h00 — VE.23: soma da combinação no núcleo e atores soltos depois do quadro

**Item:** VE.23 (docs/roadmap/40-ve.md), frente do visualizador de esforços (thread «Acelerar o visualizador de esforços (3)»).

**Medição no notebook (antes do corte).** `tools/bench/medir_troca_quadro.py` com o núcleo novo (release nucleo-windows,
árvore 3a7c0e55), OBRA-7, janela 1400 × 900, N = 30, duas rodadas: 06-LAZER troca 66–78 ms, 1º quadro ~80 ms, 2º 18–24 ms;
04-TÉRREO troca ~50 ms, 1º quadro ~78 ms, 2º ~28 ms. Perfil py-spy (--native, 12 s, 06-LAZER): troca 48 %, quadros 52 %;
`BuildBufferObjects` 21 % (VBOs 11 %, índices de linhas 5 %, de triângulos 2,5 %, MapScalars 2,7 %); rótulos 16 %
(`vtkLabelPlacementMapper`, FreeType 9 %); na troca, `cores_tqs` e `_Avaliador.componentes` à frente.

**O que mudou.**
- `nucleo/src/soma.rs`: `soma_combinacao(colunas, fatores, saida)`, a soma compensada (Neumaier, a do `sum()` do CPython
  3.12+) das parcelas f·v de cada estação, numa passada. `_Avaliador.componentes` usa o núcleo quando os fatores são
  float/int; senão (ou sem o núcleo) a conta em numpy de antes. A coluna de cada caso saiu para `_Avaliador._coluna`.
- `VisualizadorEsforcos._desenhar_diagramas`: os atores que saem da cena são soltos num `QTimer.singleShot(0)` depois do
  quadro pedido por `desenhar` (o VTK desfazia mapeadores, buffers e o posicionador de rótulos dentro da troca).
- `tools/bench/ab_troca_ve23.py`: A/B alternado no mesmo processo; `tools/bench/medir_troca_quadro.py` entra no repositório.

**Prova.** `tests/test_soma_combinacao_ve23.py` (7 casos; oráculo: `sum()` do Python estação a estação, com NaN, ±inf, ±0,
subnormais e cancelamentos; e igual bit a bit à reserva em numpy); 26 arquivos de teste do visualizador passam;
`igual_diagramas.py` 360 casos iguais e `igual_quadro_visualizador.py` 105 quadros iguais pixel a pixel contra 765a638.

**Medida (nuvem, P50 de 40, A/B no mesmo processo).** 06-LAZER troca 32,9 → 28,2 ms; 04-TÉRREO 14,8 → 12,8 ms; soltar os
atores (~3 ms) passa para depois do quadro.

**Descartado.** Limites dos pontos pelo núcleo injetados no arranjo (chaves PER_COMPONENT do VTK) para pular o
`ComputeRange` do envio: a varredura no Rust levou 2,7 ms contra ~3,5 ms do VTK e as chaves ainda caíam antes do quadro.

**Pendências.** Medir no notebook depois da mesclagem. O que sobra no 1º quadro é interno do VTK (envio de buffers e
rótulos rasterizados a cada quadro); rótulos com textura guardada exigiriam uma estratégia própria em C++.
