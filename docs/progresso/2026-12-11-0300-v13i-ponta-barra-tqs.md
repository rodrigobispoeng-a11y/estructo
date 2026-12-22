## 11/12/2026 — V.13i (VT.2c): ponta da barra do TQS na fissuração

- `vigas/fissuracao.py` (`_alem_da_ponta`, `PONTA_TQS` = 3 cm): na armação importada do TQS, o ponto entre a ponta da
  barra da face e o cobrimento do Estructo não é verificado (D-1791). OBRA-2: os 3 avisos que sobravam da VT.2b
  (V17, V38, V42) somem; as 719 seções não mudam.
- Camada das barras do TQS: o y das linhas de ferro na elevação é posição de desenho, não camada; fica a hipótese da
  D-1790 (camada só pelos cortes).
- Teste: `test_vigas_vt2b_fissuracao_tqs.py::test_ponta_da_barra_do_tqs_antes_do_cobrimento_sem_aviso`.
