## 24/12/2026 — trava de medida no notebook para os lentos

- O que mudou: `tools/ci/trava_medida.py` cria e apaga uma trava (`%PUBLIC%\estructo-medida.lock`, ou o caminho de
  `ESTRUCTO_TRAVA_MEDIDA`). No job `pytest`, com o escopo «lentos», o passo novo «espera a medida do notebook» segura
  os testes enquanto a trava existir. Se a main andar durante a espera, o job sai sem rodar e os lentos da main mais
  nova (que a fila já disparou) esperam do mesmo jeito. A trava vence em 2 h, para não prender o CI. Com a espera, o
  limite do job dos lentos foi para 210 min; os outros escopos continuam com 90.
- Por quê: os lentos de 14h31 UTC entraram no meio da medida dos pilares da OBRA-7 (PG.70–73) no notebook.
- Como a frente usa: `py -3.13 tools\ci\trava_medida.py --criar "PG.70 pilares"` antes de medir e
  `py -3.13 tools\ci\trava_medida.py --apagar` ao terminar; em Python, `with trava_medida.travar("PG.70"):`.
  Um job de lentos que já começou os testes não para: crie a trava com o notebook livre.
- Testes: `tests/test_trava_medida.py` (sem trava, espera até apagar, main que andou, trava vencida, saída do passo).
