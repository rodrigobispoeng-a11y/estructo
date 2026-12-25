## 25/12/2026 — MET.9h Telha como travamento das terças do edifício metálico

- Critério novo em Estrutura metálica, «telha como travamento das terças»: não conta (padrão, resultados iguais aos de antes), segura a mesa de cima, ou segura
  a mesa de cima com o Anexo F da NBR 14762 na sucção. Vale na terça biapoiada, na corrida e na contínua com transpasse (D-3321).
- O relatório da terça diz o que a telha fez e, quando o Anexo F não vale, por quê.
- Achado: das 85 seções Ue do catálogo, só as seis Ue 250 × 85 cabem nos limites do Anexo F. A Ue 200 × 75, padrão da macro, fica fora (bw/bf 2,67).
- Correção na D-3320: o arredondamento do Cb pode custar até 5 %, não 4 %.
- Testes: `tests/test_telha_nas_tercas_met9h.py`, contra a calculadora, em 1, 2 e 3 vãos, com carga para baixo e sucção nas três opções.
- Num galpão com pórticos a cada 7 m e Ue 250 × 85 × 25 × 3,00 sem correntes, a flexão pela sucção caiu de 162 % para 118 % (biapoiada) e de 46 % para 27 %
  (contínua).
- Achado da revisão: com escora ou mão-francesa no meio do vão, a carga para baixo comprime a mesa de baixo ali e a conta a tomava por sucção. O Anexo F
  agora fica fora quando o momento muda de sinal no vão além do que a continuidade explica.
- Pendência: ok visual. Capturas: `docs/capturas/met-9h-*.png` (roteiro `tools/bench/capturar_met9h.py`).
