## 11/12/2026 — VI.10b3h2 Viga apoiada no pilar declarado no LDF com o eixo fora da seção

- Item: VI.10b3h2 (OBRA-8, V306 Mk+ 20,2 × 9,6, D-1855).
- Achado: no LAZER a V110 lista «206P948» no eixo, mas passa 3 cm fora da face do P948; o pórtico do TQS liga (barra
  603 → nó 450) e o Estructo deixava a ponta solta. A V159 (apoiada na V110) descia 10 mm × 1,6 no VTN de PP e o P956
  levava ao baldrame a carga que no TQS vai pela V114 ao P955.
- Mudança: `importar_ldf._apoios_em_pilar_fora_do_eixo` põe o pilar declarado nos `apoios` da viga quando o nó fica
  fora da seção; `portico.estacoes_nos_pilares` liga o apoio declarado sem ligação geométrica na projeção do centro,
  por trecho rígido (D-1857).
- Testes: `tests/test_apoio_em_pilar_fora_do_eixo_d1857.py` (3; 2 falham sem a mudança). test_importar*/test_tqs_ldf*/
  test_portico* passam.
- OBRA-8: V306 Mk+ 20,2 → 11,1 (TQS 9,6); V327 21,8 → 19,1 (TQS 17,0); 04-TIPO_02 255 → 271 vigas dentro.
- Pendências: VI.10b3h3 (bloco com 2+ pilares e mola, D-1854).
