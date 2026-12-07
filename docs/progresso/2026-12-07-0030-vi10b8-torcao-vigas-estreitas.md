## 07/12/2026 — VI.10b8: vigas estreitas na torção (achado C10)

Frente «Validação por obras reais» (thread «Aceitar vigas estreitas na torção»).

O que mudou:
- `vigas/torcao.parede`: com A/u < 2·c1 e A/u > bw − 2·c1, he = bw − 2·c1 (limite da 17.5.1.4.1, como o TQS V26) em
  vez de recusar a seção; `Parede.he_limitado`; mínima longitudinal com A/u; aviso D-1228. Só recusa bw ≤ 2·c1.
  `pilares/transversal.torcao_modelo_i` com o mesmo limite.
- `vigas/dimensionamento`: TSd < `torcao_limite_trd2`·TRd2 desprezado no vão e nos subtrechos, com aviso (D-1229).
  Critério novo `vigas_torcao_limite_trd2` (padrão 0,05 = VC8_LIMDMT do TQS), lido em `processamento.parametros_da_viga`.
- Testes: `test_vigas_torcao_estreita_vi10b8.py` (novo) e o caso 12 × 60 de `test_vigas_v3_cortante.py`; o caso
  12 × 50 do pilar (`test_pilar_transversal_lance.py`) agora falha pelo espaçamento, não mais pela 17.5.1.4.1.

Levantamento no notebook (só leitura): `C:\Users\rodri\EstructoObras\entrega-c10\C10-TQS.md`. As recusadas eram
OBRA-1 3 (V109, V124, V127), OBRA-2 18, OBRA-3 16 (os 8 e 36 do relatório somavam linhas repetidas); 14 cm, exceto
V301, V313, V322 da OBRA-3 (10 × 75, COMPAT).

Pendências: rodada das três obras com o PR; cobrimento das vigas que o RELGER não lista (T.10); 17.5.1.2 nos trechos
≤ 2h; viga COMPAT (o TQS não dimensiona).
