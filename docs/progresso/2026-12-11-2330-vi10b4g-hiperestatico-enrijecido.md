## 11/12/2026 — VI.10b4g (C5): momento do pé-direito duplo da OBRA-3 × TQS (D-1848)

- Medido de novo na main com o #1375 (OBRA-3 R02, pórtico só, G+Q): o «9–15 % a mais» não existe mais. P10, lance
  13,95–17,20: VTN 6,09 × 5,99 tf·m na base (caso 7), enrijecido 4,36 × 4,37 (caso 1); deslocamentos do Hall e da
  Cobertura a ±0,1 mm do TQS. P16 no pé-direito duplo fica abaixo do TQS (base, enrijecido 1,54 × 1,85).
- Achado: o hiperestático de protensão no pórtico enrijecido. O TQS tem um só caso (5), usado nas combinações do modelo
  com MULETR e nas do VTN, e ele é o do pórtico sem enrijecer; o Estructo o resolvia de novo com as vigas de transição
  × 10 (V316/V319 protendidas) e o dos pilares caía a ~1/5 (P3 a 13,95 m: 0,51 × 2,67 tf·m).
- Mudou: `pilares_nascendo.resolver_enrijecido` resolve de novo só as cargas verticais; o hiperestático (e o «no ato»)
  vem do elástico, como os horizontais. D-1848.
- OBRA-3 R02: Σ|M − TQS| na base dos 123 lances, enrijecido × caso 11 15,3 → 7,9 tf·m (× caso 12 12,7 → 7,7). Aço dos
  81 lances redimensionados (sem P9, P13, P16, P20, P21, do método geral): 426,52 cm² antes e depois, nenhum lance muda.
- P10 (sem mudar a D-228): o 8 ø12,5 do TQS é recusado por 0,7 % (desaprumo 270° no pórtico elástico; a obra no TQS
  não tem vento nem desaprumo). P16 Superior: o aço vem do método geral (γn da D-300, φ 2,5), não do momento.
- Teste: `tests/test_pilar_nascendo_carga.py::test_hiperestatico_de_protensao_fica_o_do_portico_elastico` (13 passam;
  pórtico, VTN, hiperestático e transição: 100 passam).
- Pendências: fundações com o enrijecido; desaprumo × TQS sem horizontal (o Estructo mantém o da NBR 6118 11.3.3.4.1).
