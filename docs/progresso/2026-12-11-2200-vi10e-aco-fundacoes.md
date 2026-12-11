## 11/12/2026 — VI.10e: aço necessário de blocos e sapatas no placar (D-1884)

- `resultados_fundacoes.ler_dimsap`: tabela «Armaduras Calculadas» da DIMSAP.LST (As,det necessário por sentido,
  repetições «S1/S2» com cada nome).
- `comparar_fundacoes`: blocos com o Prin.X/Y calculado do TQS × As calculado do Estructo (linha para «(c)», total
  para «(d)»); sapatas pela área requerida da malha inferior (`sapatas_do_estructo`, `comparar_sapatas`).
- `validar_obra`: sapatas comparadas quando a pasta tem DIMSAP; `placar`: «Fundações · Aço necessário» entra na
  grandeza «Aço necessário».
- Teste com oráculo à mão: `tests/test_tqs_aco_necessario_fundacoes_d1884.py`.

- Lajes (decisão do Eng. Rodrigo 11/12, cartão «As/m nos pontos críticos»: o consumo de aço das lajes do TQS não é
  realista): `tqs/comparar_lajes.py` compara o As/m calculado no pico de cada laje maciça (CSV das faixas FAP/FAN
  extraído no notebook) com o maior As necessário das camadas do Estructo; nervuradas informativas (unidade não
  conferida). `validar_obra --lajes-tqs <csv>`; área «Lajes» no relatório e no placar.
