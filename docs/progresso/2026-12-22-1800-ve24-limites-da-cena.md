## 22/12/2026 — VE.24: limites da cena só pela linha do diagrama e pelos eixos

**Item:** VE.24 (docs/roadmap/40-ve.md), thread «Medir o visualizador de esforços no notebook».

**Medida da main (VE.21–VE.23) no notebook.** `tools/bench/medir_troca_quadro.py`, núcleo de 22/12, OBRA-7 importada,
N = 30: 06-LAZER troca 48–50 ms, 1º quadro 74–75 ms, 2º 10 ms; 04-TÉRREO 27–28, 51–53 e 11–12 ms. Antes do VE.21, a
troca da 06-LAZER era de 66–78 ms.

**O que mudou.**
- `atores_diagramas`: com os eixos na cena, o cheio e as hachuras saem da conta dos limites (`SetUseBounds(False)`); a
  linha do diagrama e os eixos têm todos os pontos do cheio, e as hachuras ficam entre eles.
- `VistaEsforcos`: sem o `vtkFrustumCoverageCuller`, que pedia os limites de todos os atores a cada quadro.

**Prova.** `tests/test_ve24_limites_da_cena.py` (oráculo: a conta do VTK com todas as camadas) e
`igual_quadro_visualizador.py`: 105 quadros iguais pixel a pixel contra f9e8687.

**Medida (notebook, P50 de 60, A/B em blocos no mesmo processo, duas rodadas).** Troca + 1º quadro: 06-LAZER
119,1 → 115,5 e 120,6 → 115,1 ms; 04-TÉRREO 83,6 → 78,6 e 77,8 → 72,5 ms. No perfil, `ResetCameraClippingRange` 10,4 → 1,9 %.
Uma terceira rodada, com a máquina ocupada, deu o mesmo sentido.

**Descartado.** Manter os atores na cena e só trocar pontos e cores: quadros iguais, mas sem ganho no 04-TÉRREO e 6 a
11 % mais lento na 06-LAZER do notebook (duas rodadas).

**Pendências.** Mandar os pontos à placa sem o deslocamento/escala automático do VTK (modo C do roteiro) ganha 17 a 24 %, mas
muda o arredondamento de até ~0,1 % dos pixels: VE.25, com ok visual.
