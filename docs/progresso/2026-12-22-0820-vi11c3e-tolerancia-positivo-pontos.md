## 22/12/2026 — VI.11c3e: tolerância das barras do negativo (3,2 %) e Md positivo nos 13 pontos, desligado (D-2491, D-2492)

- **Item:** VI.11c3e (fila da frente A: Tipo V8 no P9 e Piso 2 V5 vão 5, as duas linhas de aço das vigas > 1 % da
  obra-padrão depois da D-2490).
- **Achado 1 (`tools/bench/tolerancia_barras_relger.py`, novo):** com a As do RELGER ± 0,005 (2 casas), a área contra a
  As do próprio CG explica todas as escolhas do TQS com limite entre 3,10 e 3,31 %; a «recusa a 3,13 %» da Piso 1 V3 da
  geometria era arredondamento e a da Tipo V6 (2,9 %) era a bitola do outro lado do apoio. Só a ponta direita da Piso 1
  V4 da geometria fica fora (outra regra).
- **Achado 2:** a «Abcis.» do «M.[+] Max» do RELGER é sempre um dos 13 pontos da VGESFS; o pico entre pontos fica de fora.
- **O que mudou:** `vigas_d_tolerancia_barras` 3 → 3,2 %; critério novo `vigas_positivo_pontos_leitura` (0, desligado)
  e `dimensionamento.positivo_nos_pontos`/`pontas_de_leitura` (as pontas dos pontos saem da `vsd_nos_pontos`).
- **Medido (sem a 2.ª passada de 3 casas, pelo `--criterio`):** 3,2 % não muda nenhuma linha das duas obras (a Tipo V8 no
  P9 pede 3,44 % com o Mk do Estructo, +0,23 % sobre o do TQS). 13 pontos: Piso 2 V5 vão 5 +1,5 → +0,07 %, mas o aço
  das vigas a 1 % da obra-padrão cai 1210 → 1208/1235 (Piso 2 V2, V8); geometria igual (537/564): fica desligado.
- **Testes:** `tests/test_vigas_tolerancia_barras_d2491.py`, `tests/test_vigas_positivo_pontos_d2492.py` (contas à mão);
  padrão da tolerância nos testes da D-2435, D-2436 e D-2490. Testes de vigas e critérios (`-n 2`) passando.
- **Pendências:** Tipo V8 no P9 (esforço, +0,23 % no Mk do apoio); positivos com torção que a leitura nos pontos afasta
  (d′ e mesa do FLEXPS); ponta direita da Piso 1 V4 da geometria.
