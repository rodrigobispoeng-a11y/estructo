## 25/12/2026 — MET.28c: o que faltava nas macros de ligação

- Viga na alma do pilar U: a viga vai até a chapa, mesmo quando o eixo lançado acaba antes; pelas costas do U não sobra mais um toco dentro dele, e os parafusos ficam na parte reta da alma.
- Barra de treliça cortada por chapa de nó: o peso, a lista, o quadro de posições, o desenho e a perspectiva usam o comprimento cortado, e a chapa de nó aparece no desenho com a marca.
- Viga de pavimento inclinada: aceita todas as macros e sai na fabricação, com as pontas no ângulo certo. Escolhas na D-3420. Na planta de montagem ela fica junto das outras vigas do pavimento.
- Locação de bases: a placa da macro já saía (MET.22c). Faltava o pilar com base típica e chapa de macro soldada nele, que perdia chumbadores e grout na folha; corrigido.
- A marca da peça agora distingue as pontas cortadas em ângulos diferentes.
- Testes com conta à mão em `tests/test_macros_de_ligacao_met28c.py`; capturas por `tools/bench/capturar_met28c.py`.
- Pendências: MET.28d (cantoneiras na alma; ligação típica na viga inclinada e no pilar U).
