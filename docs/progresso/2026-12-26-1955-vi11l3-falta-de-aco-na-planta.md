## 26/12/2026 — VI.11l3: a planta de lajes mostra a falta de aço

Item: VI.11l3 (`docs/roadmap/23-vi.md`).

- Quando o aço necessário não cabe na maior bitola com o menor espaçamento, a barra leva «(*)» na chamada e a planta ganha, abaixo dela, o quadro «ARMADURA INSUFICIENTE», com a posição, o aço adotado e o
  necessário. Antes a falta só saía nos avisos da laje.
- Vale para o negativo sobre pilares, as faixas de borda e as demais barras das lajes maciças. As barras por nervura ficam de fora.
- Captura: planta negativa do Tipo do EST-OP-LAJES-C50 (`tools/bench/capturar_plantas_lajes.py --c50`).
- Testes: `tests/test_planta_falta_de_aco_vi11l3.py`.
