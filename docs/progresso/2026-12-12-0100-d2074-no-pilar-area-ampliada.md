## 12/12/2026 — D-2074 nó do pilar na área ampliada e D-2075 nó da estaca com ângulo médio (OBRA-7)

- `nos.tensoes_area_ampliada`: tensão da biela junto ao pilar σ = ΣV/(Ac,amp·sen²θ), como o TQS; `nos.verificar`
  usa ela nos nós do pilar (critério `blocos_no_pilar`, padrão «área ampliada (Fusco, TQS)»; «quarto do pilar» é a
  verificação antiga).
- OBRA-7: os nós de pilar deixam de reprovar (B5 2,72 → ok); restam os nós das estacas.
- Testes: `test_blocos_no_pilar_area_ampliada_d2074.py` (TQS B5 Ac,amp 13 598 cm² e cálculo à mão).
- D-2075: `nos.tensoes_estacas_angulo_medio`, nó da estaca com o ângulo médio pesado pela força (classe da D-240
  mantida); teste `test_blocos_no_estaca_angulo_medio_d2075.py` (ΣV = reação à mão).
- `test_blocos_nos.py::test_quatro_estacas_a_mao` passa a pedir a opção «quarto do pilar», que é o que o oráculo
  dele calcula (oráculo sem mudança).
