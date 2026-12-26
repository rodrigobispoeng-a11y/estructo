## 16/12/2026 — VI.11z15: junto da face do pilar, na planta nervurada, só as faixas da treliçada ficam sem nó (D-2339, D-2326b)

- Item: validação da obra-padrão (VI.11), a última reação fora da meta (Piso 2, V6 R mín P12 +9,5 %).
- Achado: a grelha do TQS com as cargas do Estructo já dava o valor do TQS; a V6 levava laje demais por rigidez. Duas
  peças: (1) no .GRE a V6 é retangular ao lado da treliçada (D-2326; o Estructo dava a mesa da capa); (2) no P2 o
  Estructo criava o nó (4,90; 0,155) entre a linha da face e a faixa de borda da treliçada, que o TQS não cria (o
  solver do .GRE com esse nó dá os números do Estructo). Ligar só a (1) tirava a V6 P12 e punha a V5 P16 fora: no
  Piso 2 o TQS guarda o nó da maciça junto da face (x = 7,35 no P16, 2,5 cm; a planta nervurada não usa a distância
  de 5 cm do CRITGRE). Medido em todos os cruzamentos a até 6 cm das faces das quatro plantas
  (`tools/bench/cruzamentos_face_gre.py`).
- Mudou: critério `grelha_cruzamento_face_planta_nervurada` (padrão 1, D-2339); `grelha_mesa_trelicada_retangular`
  passa a 1, só na rigidez (D-2326b: a mesa da capa segue na flexão; desenho da grelha retangular).
- Efeito (placar 48, `obra-padrao/placar48`): reações dentro da meta D-1880 267 → 268/268 (até 1 %: 223 → 234; vigas
  267/268 na tolerância v1, falta a V3 R mín P1 +4,1 %); esforços dentro da meta 1494 → 1513, até 1 % 1244 → 1266;
  vigas flexão 280/280, esforços 579/588; aço 530 igual; pilares e VTN 100 %.
- Testes: `tests/test_grelha_cruzamento_face_nervurada_d2339.py`; ajustados `test_mesa_grelha_trelicada_menor_aba_d2326`
  (D-2326b) e `test_mesa_nervurada_d1056` (oráculo da T inteira com o critério desligado). Grupos grelha, mesa,
  pórtico, treliçada, nervurada, critérios e vigas: 1915 testes passando.
- Pendências: conferir a D-2339 numa obra real V26 com treliçada e maciça na mesma planta; esforços 1513/1596.
