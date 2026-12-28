## 28/12/2026 — MET.28r3: a ponta recortada e a continuação da viga

- Dois testes lentos da MET.28k falhavam na main desde a MET.28r2. Sem chapas na alma, era erro da MET.28r: a viga recortada não continua além do corte. Com chapas, o efeito é real, e o resultado de antes era contra a segurança. D-4379.
- W 410 × 38,8 com chapas de 6,3 mm a 200 mm: leva 63 % dos 2,76 kN·m, 62 % com mais 3 m de viga na malha. O trecho solto dizia 100 %.
- O lote não pegou porque a fila só roda os testes lentos na main, depois da mesclagem.
- Testes em `tests/test_ponta_recortada_segue_met28r3.py`, um deles rápido, para o lote pegar. Mudaram duas expectativas da MET.28k que vinham do próprio programa; o oráculo do livro ficou.
