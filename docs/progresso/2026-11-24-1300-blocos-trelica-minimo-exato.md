## 24/11/2026 13h00 — Blocos: treliça elástica pelo mínimo exato (falha do bloco de 4 estacas no Windows)

**Relato.** Na pasta do Eng. Rodrigo (f80acd98), `test_blocos_armacao.py::test_necessidades_do_calculo_completo`
falhava: bloco simétrico de 4 estacas com tirantes de 398,8, 398,8, 399,5 e 410,2 kN (9,17 a 9,43 cm²). Na nuvem
passava, com os quatro iguais.

**Causa.** A solução elástica (`bielas._elastica`) minimiza a energia com as bielas só comprimidas por SLSQP. O SLSQP
parava antes do mínimo («Positive directional derivative for linesearch»), e o ponto onde parava dependia do ponto
de partida, que é um vértice dado pelo `linprog` e muda com a plataforma. Conferido na nuvem trocando o vértice de
partida: os tirantes variavam de 399,1 a 399,7 kN. Com a tolerância absoluta e forças da ordem de centenas de kN, o
erro de energia de 1e-4 aparecia como 3 % nas forças.

**O que mudou.** `_qp_por_distancia_minima`: o programa quadrático convexo resolvido de forma exata pela distância
mínima (LDP) e mínimos quadrados não negativos (Lawson e Hanson, «Solving Least Squares Problems», 1974, cap. 23),
com as forças escaladas para a ordem de 1. Não depende do ponto de partida. O SLSQP fica só se H não for fatorável.
O bloco de 4 estacas converge para 399,255 kN nos quatro tirantes (antes 399,25 na nuvem, sem convergir).

**Testes.** `tests/test_blocos_trelica_deterministica.py`: o programa quadrático contra pontos interiores
(trust-constr, oráculo independente) em problemas aleatórios; o bloco simétrico com os quatro tirantes iguais e o
mesmo resultado partindo de três vértices diferentes. Os 115 arquivos de teste de blocos passam sem mudar nenhum
valor esperado.
