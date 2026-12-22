## 11/12/2026 — VI.10b4e (C5): resto da carga do P21 da OBRA-3 (D-1845, D-1846)

- Causa: não eram as lajes do Hall e da Cobertura. A V118 do Superior passa encostada na face do P23 (sobreposição 0) e
  o TQS a apoia nele (LDF «52P23», nó 184 do .POR). Com a regra de 1 cm da D-1525 ela ficava em balanço até o P109, que
  nasce nela; o nó do P109 descia 1,2 mm (TQS 0,2) e o P109 pendurava carga no P21 pelas vigas curtas V206 (Hall) e
  V320 (Cobertura).
- Mudou: `portico._SOBREPOSICAO_MINIMA` = −1 mm (pórtico e grelha, D-1845); `esforcos_da_transicao` leva todos os
  pilares à envoltória do pórtico enrijecido, como o TQS-Pilar (PARTEPL do P21, casos 11/12 e 16/17; D-1846).
- OBRA-3 R02 (G+Q, tf, comparação de mesmo modelo): P21 Superior enrijecido 14,95 → 10,42 (TQS 10,43), VTN 14,65 →
  7,46 (6,96); soma |N − TQS| VTN 89,1 → 58,8, enrijecido 102,4 → 90,1. Aço do P21 Superior 14,73 → 6,28 cm² (TQS 3,14);
  P10 12,06 sem mudança.
- Contraprova: 5 vigas passam a apoiar em 9 obras reais, todas com o pilar no EIXO do LDF.
- Testes: `tests/test_portico_viga_encostada_pilar_d1845.py`; `tests/test_pilar_nascendo_carga.py` ajustado (D-1846).
- Pendências: VI.10b4f (P16 no enrijecido +5 tf, P10 momento); fundações com o enrijecido (D-1846).
