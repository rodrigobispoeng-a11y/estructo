## 01/12/2026 — K.3d5k2: trecho rígido da viga no pilar por padrão (D-1078)

- Item: K.3d5k2.
- O que mudou: `grelha_trecho_rigido_vigas` com padrão 1. `estructo/tqs/comparar_vigas.py`: o vão e a reação do Estructo
  são lidos entre as pontas do trecho rígido (`_pontas_rigidas`), como os eixos efetivos do TQS (DEPEV).
- Testes: `tests/test_comparar_vigas_trecho_rigido_k3d5k2.py` (oráculo à mão); `test_grelha_trecho_rigido_k3d5k`
  confere o padrão; `test_puncao_do_modelo::test_fsd_desconta_o_cortante_das_vigas_no_no_do_pilar` fixa o critério 0.
- V3 do Piso 2 do EST-CT-D4-P2 (captura no thread): negativo no P6 2 ø12,5 (TQS 2 ø12,5), positivo 2 ø10 (TQS 2 ø10).
- Aguarda o ok visual do Eng. Rodrigo (muda prancha de vigas sobre pilares largos).
