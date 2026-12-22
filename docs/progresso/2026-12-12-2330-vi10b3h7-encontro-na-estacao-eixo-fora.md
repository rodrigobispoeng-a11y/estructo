## 12/12/2026 — VI.10b3h7: pórtico da OBRA-3 em mecanismo desde a D-1857 (D-2140)

- Regressão achada pelo placar (bisect ad94480 bom, 9146559 ruim): «GL sem rigidez: nó … UX e RY», ponta da V110 do
  02-SUPERIOR da OBRA-3 R00; sem pórtico a obra perdia pilares, sapatas e brocas.
- `analitico/portico.py` (`barras_da_viga`): o encontro de vigas que cai numa estação de eixo fora (D-1523/D-1525/D-1853/
  D-1857) passa a ela em vez de ser engolido; liga no nó do pilar por elo rígido, como o FOR0001.POR do TQS (barras
  235/275/276 no nó 179 do P23).
- Teste com oráculo: `tests/test_encontro_na_estacao_eixo_fora_d2140.py` (geometria à mão; falha sem a correção com
  `MecanismoLocalizado`; cinemática do elo rígido conferida). Testes da D-1857 seguem passando.
- Medida: OBRA-3 R00 «portico: concluído» no `tools/validar_obra.py` (antes mecanismo); R02 sem o caso. OBRA-8: 3
  encontros mudam, VTN de PP ≤ 0,19 mm de diferença (LAZER), torre da escada igual.
- Pendências: nenhuma.
