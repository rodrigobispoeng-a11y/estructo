## 26/12/2026 — AS.9k Balanço e viga paralela na laje de steel deck

- O balanço de mais de 30 cm passa a ser calculado: momento negativo, cortante, flecha, ancoragem e equilíbrio do vão vizinho. Sai na verificação da
  laje, na planta e no corte da borda.
- A viga ao longo das nervuras, com laje dos dois lados, ganha barras que a atravessam e o corte D. A planta mostra também essas vigas.
- Hipóteses na D-3684. Oráculos: contas à mão no teste. Testes: `tests/test_negativa_steel_deck_as9k.py`. Capturas: `docs/capturas/AS.9k-*.png`
  (`tools/bench/capturar_as9j.py`).
- Revisão independente: reprovou a falta da majoração das lajes finas em balanço (NBR 6118, 13.2.4.1), que o teste de 60 cm repetia. O valor do teste foi
  corrigido pela norma, de 1,653 para 1,984 kN·m/m. Também entraram o aviso do balanço de través e o que falta em cada balanço que não atende.

Pendências: carga na ponta do balanço, como parede e guarda-corpo; balanço de través, para fora da última viga paralela às nervuras.
