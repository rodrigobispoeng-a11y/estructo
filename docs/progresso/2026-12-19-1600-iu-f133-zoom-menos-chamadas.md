## 19/12/2026 — IU.F133: pintura da tela inteira com menos chamadas (zoom)

Frente do modelador (60 FPS no zoom). Perfil nativo (`py-spy --native`) da repintura do zoom no LAZER da OBRA-7: ~8 %
da pintura era o PySide escolhendo a variante do `drawPolyline` a cada traço dos textos Romans (`convertibleSequence…`),
e a grade refazia o esquema de cores inteiro a cada pintura do fundo.

**O que mudou:** `TextoCad.paint`: com caneta de 1 px (cosmética), suavização e motor raster, os traços vão num
`QPainterPath` guardado no item (uma chamada por texto). Caneta larga, sem suavização, impressão e PDF: traço a traço
como antes (com caneta larga o caminho muda pixels: o contorno junta os traços que se cruzam). Grade: `drawLines` numa
chamada e `cores_da_grade()` (na planta, as cores de apoio do tema, iguais às de `cores`).
`ESTRUCTO_TRACOS_NUM_CAMINHO=0` desliga o caminho.

**Testes:** `tests/test_zoom_pintura_f133.py` (texto num caminho = traço a traço em 6 textos × 3 cores × 5 vistas,
com e sem suavização, caneta fina e larga; o caminho segue o texto; grade numa chamada = linha a linha em 4 escalas).
Roteiro `tools/bench/igual_pintura.py`: cada pavimento em 5 vistas pintado do zero, main × ramo: OBRA-7 70, OBRA-2 15,
OBRA-3 25 imagens, todas iguais.

**Medidas:** CPU de zoom + repintura (1600 × 900, LAZER, 120 por modo, A/B × main em 3 rodadas): P50 34,4/33,9/33,6 →
32,9/30,9/31,6 ms (−6 a −9 %). No `medir_modelador` o zoom fica 15–19 ms (o relógio da nuvem oscila mais que o ganho).

**Pendências:** o resto da pintura é C++ (traço das figuras ~33 %, grade suavizada ~9 %, cubetas ~15 %).
