## 23/11/2026 — Viga protendida: placas e feixes em grade (D-535)

- `estructo/protensao/grade.py`: placas de ancoragem em grade X × Y (linha ou coluna se couber), nunca uma sozinha;
  feixe em coluna; grade de cordoalhas quando a coluna de placas passa de 4. Ligado por contexto nas funções de
  `protensao.cabos` (detalhe, DXF, cortes e 3D); o VigaCalc vendorizado não muda e os testes dele continuam valendo.
- Testes: `tests/test_protensao_grade.py` (cálculo manual com as medidas do app: 9 → 3 × 3, 4 → linha, 5 → coluna
  deitada, 13 → 4 + 3 + 3 + 3).
- Capturas: viga-protendida-23-11/28 a 30.
- Pendências: confirmar a hipótese de espaçamento entre colunas de cordoalhas (D-535).
