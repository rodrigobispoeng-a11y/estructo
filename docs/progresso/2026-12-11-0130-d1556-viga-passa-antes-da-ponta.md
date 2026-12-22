## 11/12/2026 — D-1556: viga que passa pelo pilar com o eixo fora liga na projeção do centro, antes da ponta encostada

- `analitico/portico.py`, `estacoes_nos_pilares`: a regra da ponta encostada vem depois da D-1523/D-1525, como as barras
  301/303 do FOR0001.POR do TQS (V211 no P26 da OBRA-9, canto 250 nó próprio).
- OBRA-9: P26 RX −4,09 → −4,60 mrad (TQS −5,65); canto UZ +0,92 mm (TQS +1,06); P205 −8,98 → −8,35 mm (TQS −10,17).
- Teste `tests/test_portico_viga_passa_antes_da_ponta_d1556.py` (falha sem a regra).
