## 22/11/2026 — Blocos: malha uniforme nos blocos fora de grade (5, 7, 8, 10, 11 estacas)

- `armacao.secoes_uniformes` (As da malha pela seção da treliça) e `armacao.em_grade`; `armar_bloco` manda os
  blocos de 4+ estacas fora de grade para `armar_maior(..., uniforme=True)`: malha x/y + gaiola construtiva + pele
  (D-437).
- Desenho (`bloco_maior_desenho`): planta só com faixas (malha por fora da gaiola), malha nos cortes afastada das
  dobras da gaiola, croquis da malha sob os da gaiola; `bloco_desenho._corte_em` escolhe a linha com mais estacas e
  desenha as estacas além do plano abaixo do lastro.
- Correção: a chamada dos croquis dos blocos era movida duas vezes desde o #548 (BE25, B10); `b2._mover` agora só
  delega a `bd._mover`.
- Testes: `tests/test_blocos_malha_uniforme.py` (seção à mão, B1 do escritório, grade, As do cálculo, desenho,
  chamadas, 3D sem ocorrência grave). Só os testes de blocos rodados (PR em rascunho).
- Pendente: blocos em grade com tirantes diagonais (2×3, 3×3, 3×4) ainda param em «tirante fora das direções x e
  y»; fatias seguintes (3 em linha, pentagonal, 2-3, triangular, hexagonal; catálogo até 24; bloco livre).

AGUARDA VALIDAÇÃO: desenho do B1 contra o modelo do escritório e hipóteses da D-437.
