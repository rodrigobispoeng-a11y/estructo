## 26/12/2026 — MET.20n: bases de pilar metálico vizinhas na mesma fundação

- O concreto entre duas placas de base da mesma sapata ou bloco contava nas duas. Agora se reparte: cone, resina, fendilhamento, alavanca, borda, pressão e distâncias
  mínimas (D-3554).
- As vizinhas vêm sozinhas da fundação lançada, com o detalhe de cada uma. Mudou uma, a outra fica desatualizada e diz por quê.
- O 3D da calculadora mostra a placa e os chumbadores ao lado.
- A borda passou a conferir cada base em todas as rupturas que a levam: na primeira versão, três ou mais bases em fila contavam a borda mais de uma vez (achado da revisão).
- Sem vizinha, nada muda, nem o resultado já guardado.

Testes: `tests/test_bases_vizinhas_met20n.py`, com áreas e resistências contadas à mão.

Captura: `docs/capturas/MET.20n-vizinhas.png`, por `tools/bench/capturar_met20n.py`.

Pendências: placa de base do pilar treliçado, do U e da cantoneira; sapata com viga alavanca; armadura da estaca que sobe no bloco.
