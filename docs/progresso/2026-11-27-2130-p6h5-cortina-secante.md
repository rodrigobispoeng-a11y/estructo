## 27/11/2026 — P.6h5 Cortina secante

### O que mudou
- `fundacoes/cortinas/dimensionamento.py`: a secante vai ao motor do app (`SECANTE`, com `D_primaria` = Dp da cortina). A
  fatia 1 recusava (D-600).
- `aplicacoes/cortina_desenho.py`: na secante, o detalhe do FundaCalc e a tabela de ferros contam só as secundárias,
  que são as armadas (`resumo["n_armadas"]` do motor). O corte típico diz «SECANTE - 8 SECUNDÁRIAS ø60 + 7 PRIMÁRIAS ø60
  (SEM ARMADURA) C/…».
- `tools/comparar_cortina_murocalc.py`: casos C7 e C8 (secantes) comparados com o MuroCalc; os valores são todos iguais.
- Testes: `tests/test_cortina_p6h5.py`, com a contagem à mão (D-85) e os números do MuroCalc. Saíram os dois testes que
  esperavam a recusa.

### Pendências
- Os típicos do escritório são de cortina espaçada. Na secante, o item 5 (preenchimento do vão) não entra (só na
  espaçada), e o título diz «SECANTES».
