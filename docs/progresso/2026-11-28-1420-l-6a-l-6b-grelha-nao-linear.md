## 28/11/2026 — L.6a e L.6b: armadura real das lajes e grelha não linear incremental

Frente «Flechas por grelha não linear» (pedido do Eng. Rodrigo de 28/11, «Flechas por grelha não linear»).

- L.6a (NL.1): `estructo/lajes/armadura_grelha.py`, `armaduras_das_lajes(proc_lajes, snapshot)`: barra de laje da
  grelha → `els_grelha.ArmaduraBarra` com o aço das posições detalhadas (hipóteses na D-820). A thread TQS × Estructo
  junta esse dict ao das vigas em `flechas_grelha.calcular` (botão «Flechas»).
- L.6b (NL.2): `els_grelha.resolver_incremental` (etapas de carga, fissuração irreversível entre etapas, secante com
  relaxação, curva carga × flecha). O corpo da iteração saiu para `_Calculo` e o preparo para `_preparar`, comuns aos
  dois métodos; o `resolver` dá o mesmo resultado de antes (testes do S.4c e das vigas passam sem mudança).
- Achado (D-821): a secante trava num ciclo e dá 38,8 mm na laje de teste; a incremental dá 25,9 mm, a faixa à mão
  25,7 mm.
- Testes: `tests/test_flechas_grelha_nl.py` (armadura à mão, faixa de 1 m à mão por trabalhos virtuais com 5 %,
  coerência fator × momento final, curva carga × flecha, sem fissura = linear).
- Pendências: D-820 e D-821 com o Eng. Rodrigo; L.6c a L.6g na fila.
