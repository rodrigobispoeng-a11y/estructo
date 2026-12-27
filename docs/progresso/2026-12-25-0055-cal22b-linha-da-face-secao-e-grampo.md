## 25/12/2026 — CAL.22b: linha da face fora da seção do trecho e da largura do grampo; costela fora do «C=…» do grampo

- A linha da face do apoio também para na seção do trecho das vigas de altura variável (V109 e V126 da OBRA-2) e na largura, a 45°, do grampo
  de ancoragem (V801 da OBRA-2 e V902 da OBRA-3).
- Visto nas capturas e corrigido junto: a costela tracejada passava sobre o «C=…» do grampo. Nas vigas com grampo e armadura de pele, as barras de
  baixo descem até 3 mm no papel.
- Medido: textos cruzados pela linha da face de 3 para 0 na OBRA-2 (124 vigas) e de 1 para 0 na OBRA-3 (94 vigas). Mudam 10 e 14 vigas; a armadura
  não muda.
- Testes: `tests/test_linha_da_face_costela.py`, casos novos que falham na main.
- Revisão independente: aprovada; dela saíram a seção do trecho em viga em rampa e o valor da perna do grampo de cima.
- Fica na fila: a letra do corte de baixo sobre o nome do pilar («A» e «P29» na V801 da OBRA-2).
- VALIDADO por Eng. Rodrigo em 25/12/2026 (10h30, Cuiabá): ok visual nas capturas da V109, V126, V801 e V902.
