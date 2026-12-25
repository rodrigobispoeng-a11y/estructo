## 25/12/2026 — CAL.22: linha da face do apoio fora do texto «(costela)» e da letra do corte

- No detalhe das vigas, a linha da face do apoio para antes do «(costela)» e volta depois da barra (V117 da OBRA-2). O mesmo para a letra do
  corte. Vale para todas as vigas.
- Medido antes e depois: na OBRA-2 (124 vigas) o desenho muda em 16, e os textos cruzados caem de 17 para 3; na OBRA-3 (94 vigas) muda em
  12, de 15 para 1. Só mudam as linhas das faces: barras, textos, cortes e cotas ficam iguais.
- Testes: `tests/test_linha_da_face_costela.py`, conta à mão. Medida: `tools/bench/faces_sobre_textos_vigas.py`.
- Fica na fila: linha da face sobre a seção do trecho («14/30» na V109 e «14/45» na V126 da OBRA-2) e sobre o valor da perna («25» na V801 da
  OBRA-2 e na V902 da OBRA-3).
- Revisão independente: aprovada; dela saíram o teste pelo documento inteiro e a armadura da capa pré-moldada com a mesma regra.
- VALIDADO por Eng. Rodrigo em 24/12/2026 (23h45, Cuiabá): ok visual nas capturas da V117 e da V108.
