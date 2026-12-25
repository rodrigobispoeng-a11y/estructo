## 25/12/2026 — CAL.23: letra do corte de baixo fora do nome do pilar

- No detalhe das vigas, o símbolo do corte de baixo desce de 1 a 3 mm no papel quando a letra cairia sobre o nome do pilar («A» sobre «P29» na
  V801 da OBRA-2) ou sobre a linha do pilar (V310 da OBRA-3). Longe dos pilares ele fica onde estava.
- Visto na mesma medida e corrigido junto: o símbolo caía sobre o grampo de ancoragem dos positivos (V302 e V312 da OBRA-3). O grampo, com
  as barras de baixo, desce para baixo do símbolo, como os grampos dos negativos já sobem.
- Medido em 217 vigas: letras sobrepostas de 4 para 0 na OBRA-2 e de 7 para 0 na OBRA-3. O desenho muda em 5 e 11 vigas; a armadura não muda e não
  aparece sobreposição nova.
- Testes: `tests/test_letra_do_corte_nome_do_pilar.py`, que falham na main. Medida: `tools/bench/letra_do_corte_vigas.py`.
- Revisão independente: aprovada; dela saiu a linha da face do apoio, que para na seta que desceu.
- VALIDADO por Eng. Rodrigo em 25/12/2026 (11h53, Cuiabá): ok visual nas capturas da V801, V149, V302 e V310.
