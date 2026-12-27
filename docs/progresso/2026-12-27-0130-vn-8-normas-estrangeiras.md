## 27/12/2026 — VN.8, marquise e cobertura isolada por outras normas

- Campo «Norma» na calculadora de vento: na marquise, NBR 6123, ASCE 7-16 ou AS/NZS 1170.2; na cobertura isolada de duas águas, NBR 6123 ou Eurocode. A NBR continua sendo a de partida.
- A norma escolhida troca os coeficientes da cobertura e das telhas. O vento da marquise é o da NBR, no topo do edifício; no Eurocode, a pressão é a de pico dele.
- Coeficientes lidos na tela do Notus e conferidos: Eurocode com a tabela da norma; ASCE com um exemplo publicado, que pede mais que o Notus (vale o maior).
- Notus × calculadora na cobertura obstruída e na marquise pela NBR: iguais (D-4093).
- Hipóteses: D-4094 a D-4096. Testes: `tests/test_vento_normas_estrangeiras_vn8.py`. Capturas: `tools/bench/capturar_vn8.py`.
