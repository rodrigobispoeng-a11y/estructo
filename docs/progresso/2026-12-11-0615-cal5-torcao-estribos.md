## 11/12/2026 — CAL.5 calibração do detalhamento: estribos de torção (D-1822, D-1823, D-1824)

- Item: etapa de calibração do detalhamento automático (objetivo de 29/11/2026), fatia CAL.5 (empilhada na CAL.4, #1334).
- Mudou: `vigas.torcao.estribos(minima_unica=)` (D-1822, critério `vigas_torcao_minima_unica`): com torção, a mínima
  vale uma vez para a soma das armaduras calculadas (17.7.2.3), como o «Asw[C+T]» do TQS.
  `vigas.dimensionamento._faixas_de_estribos` (D-1823, critério `vigas_torcao_por_trecho`): cada trecho de estribos
  com o maior |T| lido nele (`leituras_torcao`, `tsd_do_trecho`); o limite de 5 % de TRd2 (D-1229, conferido) também
  por trecho. D-1824 (critério `vigas_estribo_trecho_economia` = 3): uma bitola por vão nos trechos e trechos vizinhos
  juntos quando separá-los economiza menos de 3 estribos.
- Medição (nuvem, OBRA-2, 121 vigas com armadura do TQS): estribos 839 → 741 kg (TQS 841), total 3 802 → 3 704 kg
  (TQS 3 893); 7 vigas mudam, nenhum aviso novo. V208 ø5 c/8 → ø5 c/14 a c/17,5 (TQS c/12 e c/15). OBRA-3 R02: só a
  V902 tem torção (682 → 678 kg).
- Teste: `tests/test_torcao_estribos_cal5_d1822.py` (19/50 C30 da V208: Ae, TRd2, Asw,mín, A90/s e os espaçamentos à
  mão, iguais aos do RELGER do TQS; biapoiada com torção em degrau para os trechos e o limite de 5 %; junção dos
  trechos).
- Pendências: ok visual (capturas V208, V207, V204). Fila: torção de V123/V139/V140 só no Estructo (modelo); Tsd dos
  balanços maior que o do TQS; trechos cortados nas cargas concentradas.
