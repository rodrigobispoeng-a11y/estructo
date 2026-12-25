## 25/12/2026 — PRE.23a2 e PRE.23a3: laje π no edifício pré-moldado, com desenho da peça e planta de montagem

- **Lançamento:** ferramenta «Laje π» ao lado da alveolar. Os painéis enchem o contorno, o de borda sai cortado igual dos dois lados sem perder as nervuras, e a sobra pequena vira faixa concretada no local. Seções genéricas, por medidas ou da pasta de fôrmas do usuário.
- **Cálculo:** cada painel com o vão, o apoio, as paredes e as cargas concentradas dele; painéis iguais são a mesma peça, com a armadura que atende todos. O que o cálculo não cobre sai NÃO VERIFICADO, com o motivo (D-3344 e D-3345).
- **Resultados:** Central, memória, relatório de peças com as armaduras, propriedades, planta e 3D.
- **Desenho:** a prancha da peça LP1, LP2… tem a fôrma, a armadura de cada nervura e as telas; a planta de montagem traz a marca, o peso, as alças e o quadro de cada painel (D-3346).
- **Correção no cálculo do painel:** as barras de cima passam a caber dentro do estribo, que tem a largura de baixo da nervura.
- **Testes:** `tests/test_laje_pi_edificio_pre23.py`, com as medidas e as cargas por conta à mão.
- **Fora:** protensão, incêndio, alça e ancoragem dela, ligação soldada entre painéis vizinhos.
