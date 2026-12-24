## 24/12/2026 — CAL.18: barra de baixo no degrau do fundo da viga (D-2705)

- Causa: sem momento positivo no apoio, a barra de baixo da viga mais alta passava para dentro da vizinha mais rasa, fora do concreto.
- TQS (desenhos de oito obras): essa barra para no cobrimento da face oposta do apoio e dobra para cima; a da viga mais rasa entra reta.
- Mudou no detalhe: o mesmo padrão, com a perna calculada (9.4.2.3 e 9.4.2.5); no degrau dentro do vão, a barra se parte em duas.
- Mudou na conferência: com desnível no topo, a barra que vem do fundo mais alto conta com o braço dela.
- Mudou no desenho: o corte mostra a barra da viga mais rasa no nível dela; a ponta dobrada no degrau não leva cota; o valor do trecho reto
  desvia do «C=…» da barra curta de dentro (apontado na V305 da OBRA-3, que hoje já sai limpa; o mesmo encontro foi achado na V17); a chamada
  da pele no corte desvia das outras (V128 da OBRA-2).
- Medido, main × ramo sobre o mesmo dimensionamento (aço de todas as vigas):

| Edifício | Antes (kg) | Agora (kg) | Vigas com degrau no apoio | Fora do concreto, antes → agora |
|---|---|---|---|---|
| OBRA-2 (122 vigas) | 7 263,4 | 7 273,4 | 5 | 0 → 0 |
| OBRA-3 (93 vigas) | 3 382,6 | 3 382,8 | 2 | 2 (V902, V310) → 0 |

- A V126 da OBRA-2 tem o degrau no meio do vão, fora dessa contagem: 41,3 → 48,6 kg, sem aviso de ancoragem (a barra do
  trecho mais raso entra ℓb antes do degrau).
- Em 300 vigas de ensaio sorteadas (balanços, degraus no apoio e no vão, topo em desnível), a barra da viga mais alta que passava do degrau
  no nível do fundo dela (304 casos na main) agora dobra no apoio. A curta que cruza o degrau é desenhada e contada junto do fundo mais alto.
- Testes: `tests/test_barra_de_baixo_no_degrau_d2705.py`, contas à mão.
- Emenda de barra com mais de 12 m (D-519), também em viga sem degrau: a 1ª peça não passa mais da ponta da própria barra. Antes, quando só a
  perna não cabia, ela saía da viga.
- Revisão independente em quatro rodadas; as três primeiras reprovaram e cada caso ganhou teste:
  1. vão perto de 12 m parava antes da face; o corte sobrepunha barras; a barra curta sobre o apoio era tratada com dois níveis;
  2. a peça emendada passava da face oposta; o reforço se repetia com desnível no topo; o 3D quebrava com a barra acima do meio da altura;
  3. o balanço mais raso perdia a barra de baixo; o degrau perto da ponta deixava um trecho vazio; o reforço se repetia com degrau no vão.
  A 4ª aprovou. Da lista dela, a barra repetida entre dois degraus próximos foi corrigida depois.
- Ficou na lista: com a seção muito superarmada e barras em dois níveis, o fator do braço pode contar até 8 % a mais (só visto em conta isolada).
- Ficam para depois: «C=…» sobre o valor na barra de cima muito curta (V125 e V134 da OBRA-2); a V130 da OBRA-2 segue com erro no detalhe,
  como antes.
- Captura: `docs/capturas/cal18-positivo-no-degrau.png` (viga de ensaio).
- Aprovação visual: o Eng. Rodrigo aprovou em 24/12/2026 (16h42 UTC) as capturas de antes e depois.
