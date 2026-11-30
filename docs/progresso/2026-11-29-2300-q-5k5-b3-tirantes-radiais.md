## 29/11/2026 — Q.5k5 B3 do quadro de armaduras com os tirantes radiais

- Causa do CT-B2-h80 «abaixo do TQS»: a coluna B3 somava só as linhas de tirantes em x e y; no 2-1-2 a treliça
  elástica leva tração por tirantes radiais até a estaca central (91 a 110 kN), que ficavam fora.
- `comparacao.armadura_inferior`: B3 pela soma por corte das componentes (`armacao.secoes_uniformes`, a conta da
  malha uniforme D-437). Em grade dá o mesmo de antes (CT-B1-h80 10,09/7,74); CT-B2-h80 4,80 → 8,37/7,70 cm² contra
  7,87 do TQS sem o 1,25. O detalhamento já usava essa soma: só a coluna de comparação mudou.
- Teste novo no `test_validacao_blocos_d247.py` (corte x = −0,30 à mão a partir das forças da treliça); roteiro e
  README regerados; nota na D-247.
- D-705 aberta: multiplicador 1,25 do TQS na malha distribuída (Blévot 1967, malha ≈ 80 % da ruptura).
