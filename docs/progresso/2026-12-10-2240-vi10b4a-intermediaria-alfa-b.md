## 10/12/2026 — VI.10b4a: seção intermediária da flexão oblíqua como o TQS (P3 da OBRA-3, D-1760)

- `pilares/pilar_padrao.py`: `piso_m1d_a` nos quatro métodos do pilar-padrão (sem o «≥ M1d,A» quando falso);
  `obliqua.md_tot_direcao` repassa.
- `pilares/secoes_lance.py`: `DirecaoLance.md_meio` (αb·M1d,A + M2) e `intermediaria_alfa_b` em
  `analisar_lance_pilar_padrao`; a seção intermediária e a outra direção do máximo de 1ª ordem usam o `md_meio`.
- Critério `pilares_intermediaria_alfa_b` (padrão sim), `OpcoesPilar.intermediaria_alfa_b`; memorial mostra a linha
  «Seção intermediária: αb·M1d,A + M2».
- OBRA-3 na nuvem (rodar.py da CAL.1): P10 60,4 → 46,7 kg (TQS 47,1); P3 193,5 → 191,4 (TQS 112,7); total dos pilares
  1 172 → 1 156 kg (TQS 1 365); nenhum pilar pior.
- Pendência (VI.10b4b): lance de pé-direito duplo do P3, governado pelo topo e pela base no pórtico elástico (= VTN do
  TQS, P110 nascendo em viga); falta saber como o TQS-Pilar usa os casos VTN nos vizinhos da transição.
- Testes: `tests/test_pilar_intermediaria_alfa_b_d1760.py` (6) e os de pilares.
