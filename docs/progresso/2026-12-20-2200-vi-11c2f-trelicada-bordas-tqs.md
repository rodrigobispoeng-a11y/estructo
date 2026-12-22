## 20/12/2026 — VI.11c2f: carga da treliçada com as bordas a 1,01·p·b e as vigotas com o resto (D-2412)

- O que mudou: critério `cargas_trelicada_bordas_tqs` (padrão sim); `cargas._bordas_da_trelicada_tqs` reparte as frações
  da carga pela malha (D-2332): barras retangulares 1,01·p·b·L, vigotas o resto de 1,01·p·A.
- Obra-padrão (`/mnt/project-files/estructo/obra-padrao/placar70`): esforços apertada 1587 → 1593/1596; reações 267/268;
  aço 536/536. Restam P8 lances 4/6/7 e Tipo V5 R P16 (mal condicionada).
- Testes: `test_trelicada_bordas_tqs_d2412.py` novo; `test_edificio_teste_tqs_parte3.py` fixa o critério em não.
- Pendências: PP das vigotas da L1 (enchimento); geometria VI.11c2b (P3).
