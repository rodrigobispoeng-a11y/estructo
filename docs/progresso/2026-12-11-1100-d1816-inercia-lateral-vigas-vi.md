## 11/12/2026 — VI.5c (OBRA-9): deriva sob cargas verticais × TQS, 3ª fatia (D-1816)

- D-1816: no Modelo VI a viga flete no plano do piso com a inércia da alma retangular h·bw³/12, integral (sem 0,4, sem
  mesa, sem o ×10 do P16), medida no .RSX do TQS V22 (OBRA-9 123 barras, OBRA-10 76, razão 1,000). Critério
  `portico_inercia_lateral_vigas`, padrão pelo modelo (IV continua como antes; o TQS IV usa 10 m⁴ fixos, fila).
- OBRA-9 em VI × VTN (sobre o #1351): erro mediano/médio de |M| dos pilares 8/10 % → 6/8 %; Cobertura rms no plano
  0,69 → 1,27 mm (TQS 1,55). OBRA-10: 8/10 % → 7/9 %.
- Teste: `test_portico_inercia_lateral_vigas_d1816.py` (oráculo à mão).
- Pendências: translação em x do Superior (−1,94 × −1,44 mm), P104, P205; IV com 10 m⁴ fixos.
