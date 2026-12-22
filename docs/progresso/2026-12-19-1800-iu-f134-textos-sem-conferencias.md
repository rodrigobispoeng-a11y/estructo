## 19/12/2026 — IU.F134: textos da tela sem as conferências por texto (zoom com a planta toda)

Frente do modelador (60 FPS no zoom). O «zoom 15–19 ms» do `medir_modelador` era a média de 20 passos que vão
aproximando (cada passo pinta menos); com a planta toda à vista o passo da roda custa 27–29 ms no LAZER e no TÉRREO da
OBRA-7 (série nova «zoom com a planta toda (1 passo)», cada amostra numa escala nova). Na pintura da planta toda, os
~790 textos custam ~12 ms: ~4 ms nas conferências por texto dentro do `paint` (o tuple da pintura, a dica de
suavização, o tipo do motor), ~4 ms no traço e ~3–4 ms no percurso do Qt (caixa em Python, duas por texto).

**O que mudou:** `CanvasDesenho2D.paintEvent` arma a pintura da tela quando a vista suaviza e não é OpenGL;
`TextoCad.paint` guarda (caneta, caminho) do texto de 1 px pintado nessa condição (`_rapida`) e, nas pinturas armadas
seguintes, só põe a caneta, o pincel vazio e desenha o caminho. `setText`, `setFont`, `setBrush`, `espessura_papel` e
`centrar_linhas` (agora propriedades) esquecem o atalho. O PySide entrega um objeto novo do pintor a cada item: a
conferência fica na vista, uma vez por pintura. `ESTRUCTO_TEXTO_RAPIDO=0` desliga.

**Testes:** `tests/test_zoom_pintura_f134.py`: cena com 30 textos (cores, giros, caneta fina e larga, linhas
centradas) em 4 zooms, duas fotos por zoom, igual à mesma cena com o atalho desligado; cada mudança esquece o atalho e
a tela segue igual à pintura conferida; fora da vista (imagem com e sem suavização) o atalho não é usado (o tuple da pintura é lido); a vista só arma suavizada. Mutações conferidas
(caneta trocada e `setBrush` sem esquecer: os testes falham). `tests/test_tag_do_ferro.py`: o filtro dos textos da tag
lia `hasattr(centrar_linhas)`, que agora todo texto tem; passa a pegar o texto de duas linhas.
`tools/bench/igual_pintura.py` main × ramo: OBRA-7 70, OBRA-2 15, OBRA-3 25 imagens, todas iguais.

**Medidas:** laço da planta toda do LAZER (`tools/bench/pintura_toda_laco.py`, 1600 × 900): ~28 → ~25 ms. Na janela
(`medir_modelador.py`, A/B alternado × main): zoom com a planta toda LAZER 28,9/28,2 → 27,5/26,7, TÉRREO 27,4/29,5 →
26,3/23,5 ms.

**Pendências:** a planta toda ainda passa da meta (16,7 ms): textos (traço ~4 ms, percurso ~3–4), cubetas ~5, grade
suavizada ~3, figuras. `tools/bench/pintura_toda_laco.py GRUPOS=1` dá o custo de cada grupo de itens.
