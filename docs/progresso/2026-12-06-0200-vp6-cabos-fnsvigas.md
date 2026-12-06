## 06/12/2026 — VP.6 detalhe dos cabos da calculadora protendida igual ao do FNSvigas

Pedido do Eng. Rodrigo (05/12/2026): detalhamento dos cabos idêntico ao do FNSvigas.
- `vpro.cabo_para_detalhe`: o cabo da calculadora (pontos, Hermite) vira o «cabo calculado» do VigaCalc, de face a
  face, nós nos eixos dos apoios; `vpro.documento_cabos`: elevação e cortes de cada cabo pelo `protensao.cabos` (o
  mesmo da viga protendida do modelo: pilares como na passiva, ESC H/V, ticks, cortes abaixo), um cabo abaixo do outro.
- Janela: ação «Detalhar cabos» no menu Resultados e na barra, ao lado de «Detalhar passiva».
- Testes: `tests/test_vpro_vp6.py`, `tests/test_vpro_w10b_tela.py`. Captura `docs/capturas/VP6-cabos.png`.
- Pendência: os ajustes do editor de cabos do modelo (aba Protensão) ainda não existem na calculadora.
