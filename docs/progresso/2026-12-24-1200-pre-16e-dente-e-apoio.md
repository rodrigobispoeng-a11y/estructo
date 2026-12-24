## 24/12/2026 — PRE.16e — Dente e apoio da viga pré-moldada como no TQS

- **O que mudou:** tirante, costura, grampos, suspensão, estribos e comprimentos dos laços das pontas seguem a regra tirada de 399 pontas detalhadas no TQS. A conta anterior, pela
  NBR 9062, fica no critério «pontas da viga pela NBR 9062».
- **Aviso novo:** a peça em que o tirante adotado fica abaixo do da norma.
- **Critérios:** força horizontal no apoio passa de 0,165 para 0,20; novos γn das pontas (1,2) e «pela NBR 9062».
- **Conferência:** áreas de cinco pontas e quantidades de duas contra a obra de referência; o resto à mão (`tests/test_ponta_adotada_pre16e.py`).
- **Rótulo da suspensão:** o espaçamento conta os vãos entre estribos (4 ø 5 em 16 cm = c/5), nas duas opções.
- **Revisão:** a primeira rodada reprovou: dentes de 25 cm recusados pela costura, reações altas recusadas na ponta sem dente, estribo de suspensão fora da parte engrossada da viga I
  e costura do dente abaixo da norma. A segunda achou dentes recusados pela biela por causa da escolha das barras do tirante. Corrigido com teste.
- **Pendências:** D-2823 (biela do dente, normal da viga).
- **Capturas:** `docs/capturas/pre-16e-com-dente.png` e `docs/capturas/pre-16e-sem-dente.png`.
