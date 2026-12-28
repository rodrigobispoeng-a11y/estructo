## 26/12/2026 — VN.4, vento em cilindros, reservatórios, silos e cúpulas

- Três tipos novos na calculadora de vento: cilindro (em pé ou deitado; cobertura plana, cônica, em cúpula ou topo aberto; no chão ou elevado), cúpula sobre o
  terreno e corpo de seção constante, com as 18 seções da Tabela 14.
- Resultados: pressões em volta da parede e ao longo da cobertura, arrasto por trecho de altura, momento no nível do terreno, arrancamento da cobertura e as piores
  pressões para chapas e fixações.
- Tabelas 13, 14, 21 e 22 da NBR 6123:2023 em `estructo/cargas/vento_redondas.py`. Figura em `estructo_ui/janelas/croqui_vento_redondo.py`.
- Testes: `tests/test_calculadora_vento_redondas_vn4.py`, com contas à mão e integrais fechadas. Capturas: `tools/bench/capturar_vn4.py`.
- Hipóteses: D-4090. Pendente: comparar com o Notus na tela.

Revisão independente (26/12/2026): reprovou a primeira versão, corrigida com teste. A flecha zero quebrava a figura; a cobertura do reservatório elevado usava a altura da
parede em vez da altura até o terreno; e o momento não somava o da sucção na cobertura.
