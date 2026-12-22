## 11/12/2026 — VI.10b4f (C5): P16 e P10 da OBRA-3 (D-1847)

- Causa do P16: o P108 nasce na V114 do Superior como pilar tracionado («NAS TRACAO») e pendura a V114 na V316 da
  Cobertura. O TQS não trata a V114 como transição (LDF sem o «R»; no RSX o caso 1 dá na V114 o mesmo que o VTN); o
  Estructo a enrijecia × 10 e ela levava ao P16 a carga que o P108 deveria subir.
- Mudou: `pilares_nascendo.vigas_de_transicao` pula o pilar de trabalho «Tração e compressão»/«Só tração (tirante)» na
  viga da base e inclui a viga do topo (`vigas_dos_tirantes`, trazida da `tqs/ida.py`, D-1624). D-1847.
- OBRA-3 R02 (G+Q, tf): P16 Superior enrijecido 38,95 → 35,49 (TQS 33,20); soma |N − TQS| dos 120 lances, enrijecido ×
  caso 1, 90,1 → 66,8 (VTN igual, 58,8). Aço do P16 Superior: recusado → 23,56 cm² (TQS 9,82, 8 ø12,5).
- P10 (sem mudança): o lance do Superior sozinho dá 6 ø10 = 4,71 cm², igual ao TQS. Os 12,06 são a uniformização D-228
  com o lance de cima (Hall + Cobertura, λ 80): o Estructo pede 6 ø16 (momento VTN no pé 1135 × 1006 tf·cm do TQS) e o
  TQS 8 ø12,5 em cima com 6 ø10 embaixo, o que a D-228 não deixa.
- Testes: `tests/test_pilar_nascendo_carga.py` (3 novos), mais os de ida/VTN/nascendo (52 passam).
- Pendências (VI.10b4g): momento VTN 9–15 % acima no pé-direito duplo (deslocamento do Hall 0,3 mm maior sob o empuxo
  do P801) e o P16 Superior no método geral (23,56 × 9,82).
