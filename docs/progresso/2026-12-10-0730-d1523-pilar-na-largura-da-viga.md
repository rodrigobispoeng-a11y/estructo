## 10/12/2026 — D-1523: pilar na largura da viga, com o eixo fora da seção (VI.5, OBRA-9)

- `estructo/analitico/portico.py` (`estacoes_nos_pilares`): sem cruzamento nem ponta encostada, a viga cuja largura
  cobre o centro do pilar ganha a estação dele na projeção do centro, com o offset rígido da ligação; aviso
  K2-PILAR-NA-LARGURA. Oráculo: FOR0001.POR do TQS da OBRA-9 (P205 nó 443 → nó 444 da V211 pela barra rígida 483).
- Teste `tests/test_portico_pilar_na_largura_d1523.py` (2 casos; o principal falha sem a correção). 124 arquivos de
  teste do pórtico, grelha, transferência, T.10h, PB.8b, Modelo VI e pilar que nasce em viga passam.
- Medido em 7 obras: muda só a OBRA-9 (P205 e P12 na V211) e a OBRA-13 (P203 na V210); N dos lances mudados da OBRA-9
  22 % → 16 % de erro médio (P12 590 → 378 × 379 kN), M no mesmo nível. Empilhado no PR #1202.
