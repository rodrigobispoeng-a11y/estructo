## 26/12/2026 — TK.5e: a perna da solda vai ao componente do Tekla

**O que mudou**
- A perna da solda mudada no Estructo muda as soldas do componente em quatro deles: chapa de topo (144), chapa simples (146), placa de base (1042) e enrijecedores (1003).
  Antes era só listada, para mudar no Tekla.

**Oráculo** (`tests/test_tekla_componentes_tk5d.py`): os números das soldas vistos na rodada de 25/12 no Tekla 2025, e o Tekla de mentira, que devolve a menor das pernas.

**Pendências**
- Conferir no Tekla com `tools/bench/tekla_componentes_daqui.py --segunda`, que também sonda as talas das mesas, a viga soldada, os outros componentes e a viga inclinada.
