## 22/12/2026 — VE.21 e VE.22: cores em bytes para o VTK e rótulos dos extremos em vetor

- Itens: VE.21 e VE.22 (`docs/roadmap/40-ve.md`), thread «Acelerar o visualizador de esforços (3)».
- Perfil novo da troca de combinação (main 6e2b8e4, OBRA-7, pickle `privado/DESEMPENHO/VE/o7-portico-04-06-main-e8ad710.pk`):
  CPU da troca 06-LAZER 28–32 ms, 04-TÉRREO 15–17 ms (P50; o container oscila ±3 ms entre rodadas). Dentro de
  `atores_diagramas` (~22 ms na 06-LAZER): rótulos ~6 ms, cores (núcleo) ~4 ms, hachuras (núcleo) ~3 ms, o resto em
  pedaços de 0,3 a 1 ms; fora dele, `ve.cena` ~3 ms e `componentes` ~2 ms. O 1º quadro depois da troca (py-spy, xvfb)
  gasta ~15 % em `BuildBufferObjects` do VTK (envio dos pontos com o deslocamento e a escala, cuja faixa de valores o
  VTK recalcula, ~metade; índices das linhas ~2–3 %; dos triângulos ~1 %) e o resto na pintura por software do xvfb.
- VE.21: cores já em bytes. A troca fica igual (o núcleo gasta o mesmo); o VTK deixa de converter as cores a cada
  troca (MapScalars dos 5 atores 3,0–3,7 → 1,7 ms) e as cores ocupam 17 MB a menos. Roteiro A/B no mesmo processo:
  `tools/bench/ab_cores_bytes_ve21.py`.
- Tentado e descartado: as faixas cheias já em triângulos de 32 bits (o VTK sobe os índices sem triangular): o quadro
  saiu igual pixel a pixel, mas o ganho medido ficou dentro do ruído (a triangulação custava ~1 % do quadro).
- VE.22: rótulos em vetor, ~1 ms a menos na 06-LAZER e na 04-TÉRREO.
- Conferência: `tests/test_cores_bytes_ve21.py`, `tests/test_rotulos_ve22.py` (no job do núcleo também o VE.21);
  testes do VE.18/VE.20 compararam as cores pelo que vai à placa; `igual_diagramas.py` 360 casos iguais à main;
  `tools/bench/igual_quadro_visualizador.py` (novo) 105 quadros iguais pixel a pixel à main.
- Pendências: o que resta na troca é espalhado (cada passo ≤ 4 ms); o 1º quadro tem ~25 ms de buffers do VTK que
  só somem guardando os atores entre trocas (o VTK refaz tudo quando os pontos mudam). Medir no notebook troca + 1º
  quadro antes de outro corte.
