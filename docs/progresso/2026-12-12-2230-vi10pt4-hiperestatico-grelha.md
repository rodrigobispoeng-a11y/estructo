## 12/12/2026 — VI.10pt4: hiperestático de protensão do processamento também na grelha das lajes, como o TQS (D-2103)

- `vigas/processamento.py`: `resolver_grelha` leva às RPUs sem o «Calcular hiperestático» o cálculo do processamento
  (`hiperestatico.pavimento_efetivo`, o mesmo do pórtico), com a grelha sem o caso da própria chamada; `automatico=False`
  volta à LP.4 (o editor de lajes protendidas usa assim). Critério novo `lajes_prot_hiperestatico_grelha` (Sim).
- `lajes/hiperestatico.py`: `na_grelha`, `vigas_sob_rpu`, `sem_hiperestatico`; `pavimento_efetivo(..., ligado=)`.
- `protensao/processamento.py`: a viga protendida sob a RPU sai sem o caso (o VigaCalc já tem o hiperestático do
  próprio cabo).
- Teste com oráculo: `tests/test_hiperestatico_na_grelha_d2103.py`; o da LP.4 passa a pedir a grelha do editor.
- Medida: OBRA-9 R02 L207, caso HIPER na vigota −1,49 a −1,67 kN·m (TQS −1,72); erro médio do Md das vigotas da obra
  47,6 → 34,8 %. OBRA-3: HIPER igual ao do TQS na linha; Md < 90 % do TQS 35 → 39 (R00) e 34 → 37 (R02), vigotas que
  já estavam abaixo do TQS (fila).
