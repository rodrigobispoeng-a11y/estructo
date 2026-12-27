## 25/12/2026 — MET.24d: colapso por elementos finitos igual em qualquer máquina

O colapso da VS 250 × 27 do teste saía 2,121 ou 2,160 vezes a carga, com deformação plástica de 0,0958 % ou 0,1113 %, conforme o processador.

Causa: o sinal de um modo de flambagem é arbitrário e saía ao acaso das contas do processador. A imperfeição soma o modo da barra inteira com o das chapas. Com os dois no mesmo
sentido ou em sentidos opostos, a barra resiste diferente. Forçados os quatro sinais, a conta dá os mesmos dois resultados em qualquer processador. Na seção simétrica só um dos
sentidos era calculado, e podia ser o mais resistente (1,8 % acima).

- Sinal dos modos, e base dos modos de mesmo autovalor, presos a direções fixas (`_repetivel` em `estructo/aco/perfil_mef.py`).
- Seção simétrica com as chapas onduladas: calculam-se os dois sentidos da onda e vale o menor. A revisão independente mostrou que inverter a barra torta não bastava nos tubos. O cálculo do colapso pode levar até o dobro do tempo nesses casos.
- Na seção sem simetria os dois lados já eram calculados; a onda das chapas fica num sentido só (D-3190).

Testes: `tests/test_aco_perfil_mef.py`. Conferido com o OpenBLAS nos núcleos Haswell e SkylakeX em quatro perfis, e também Sandybridge na VS.
