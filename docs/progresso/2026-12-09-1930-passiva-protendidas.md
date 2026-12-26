## 09/12/2026 — Passiva das vigas protendidas: bitolas, negativos repetidos e escala do corte (OBRA-3 R02, VP201)

- A passiva das protendidas usa os critérios de detalhamento das vigas de concreto armado (`parametros_armacao`:
  bitola de flexão por seção, barras por face, folga); antes saía com os padrões da armação (Ø16 fixo).
- Negativos de apoios na mesma zona de Md < 0 não se empilham mais: a longa de um apoio que já cobre a zona com área e
  MRd suficientes serve aos outros, esticada até as ancoragens deles (VP201: 4 camadas de 2 Ø10 iguais → 1).
- Corte das ancoragens ativa/passiva em 1:25 (CORTE 2,0 com a elevação em 1:50), a escala do corte da seção.
- Testes em `tests/test_protensao_w1_processamento.py`.
