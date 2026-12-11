## 10/12/2026 — P.4e3d3e Nervuras: anéis pelo tamanho na tela (vista 3D e render)

- Eng. Rodrigo (10/12 22h10 UTC, no viewer): «algumas barras ainda ficam lisas mesmo com a vista próxima». Causa: cada
  trecho de 25 cm era feito com 14 anéis por passo (~40 mil triângulos num ø10) e o orçamento de 1,5 milhão acabava em
  poucas dezenas de trechos; os outros ficavam lisos mesmo perto.
- `colisao.nervuras`: `aneis_por_passo` (NIVEIS_ANEIS: 14 a partir de 24 px de passo na tela, 8 a partir de 10 px,
  5 abaixo); `escolher` põe o nível em cada `Trecho.aneis` e conta o custo com ele; as malhas guardadas são por
  (barra, trecho, anéis). De perto nada muda (14 anéis); um pouco mais longe o trecho custa ~1/3 e cabem ~2,8× mais.
- Mesmo ajuste no viewer web (P.4e3d3d, #1275: 4/6/10 anéis).
- Teste: `test_aneis_pelo_tamanho_na_tela_cabem_mais_trechos` (oráculo à mão no cabeçalho).
