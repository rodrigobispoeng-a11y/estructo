## 06/12/2026 — LP.2b: extração dos momentos da grelha ao longo da RPU

Frente «Lajes protendidas» (thread «Mostrar diagramas das lajes protendidas»).

- `estructo/lajes/esforcos_rpu.py`: as barras de laje da grelha viram campos de momento por metro (a mesma conta de
  `lajes.visualizar.diagramas`, por combinação); em cada estação ao longo do eixo da faixa da RPU (passo de 0,10 m e
  as pontas), uma linha de corte atravessa a região de extração (a faixa da RPU ou as RTEs que a citam, com a % e o
  ângulo de projeção) e soma m_n × comprimento em cada barra. Saída `EnvoltoriaRpu`: total da faixa (kN·m) por
  combinação, por metro (média na largura), picos por metro no corte e as envoltórias máxima e mínima.
- Hipóteses em D-1152 (corte e ângulo de projeção, m_n = m_x·cos²α + m_y·sen²α sem momento volvente, média no nó).
- A envoltória alimenta o modo Elevação (LP.3): traçado inicial, número de cabos e diagramas da RPU.

Testes: `tests/test_lajes_protendidas_esforcos_rpu.py` (qL²/8 × largura, RPU que pega parte das faixas, RTE com 30° e
60 %, envoltória entre combinações, propriedade aditiva na largura, grelha real igual à soma das barras).
