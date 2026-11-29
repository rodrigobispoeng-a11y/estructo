## 28/11/2026 — «Indeformada» no resultado Deslocamentos (TQS × Estructo, captura 48)

- Visualizador de esforços: grupo «Deslocamentos» com o botão «Indeformada» (ícone novo `indeformada.svg`), ligado por
  padrão e ativo só no resultado Deslocamentos, como o «Mostrar indeformada» do TQS V26.
- No resultado Deslocamentos, as barras analíticas coloridas (laje, viga, pilar) saem de baixo da deformada; no lugar
  delas, a indeformada em linhas cinza finas (o eixo das barras pelas estações do diagrama). Desligado, fica só a
  deformada. Nos esforços, tudo volta como antes.
- Teste: `tests/test_indeformada_visualizador.py` (balanço: a indeformada vai de z = 0 a z = 3 m em x = y = 0).
- Captura: `docs/capturas/indeformada-deslocamentos.png`.
