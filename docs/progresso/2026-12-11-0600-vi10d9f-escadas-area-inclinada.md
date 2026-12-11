## 11/12/2026 — VI.10d9f: escadas da OBRA-4 carregadas como o TQS

- `cargas/somatorios.py` (`_escadas`): revestimento e acidental do lance na área inclinada (projeção / cos α), como o
  GREFOR.LST do TQS; critério novo `cargas_area_escada` (padrão «Área inclinada do lance (TQS)», opção «Projeção
  horizontal»; D-1676, cartão ao Eng. Rodrigo com a recomendação adotada). Peso próprio sem mudança (volume real).
  A ida ao TQS (`tqs/ida.py`) leva o mesmo total.
- `tqs/importar_ldf.py` (`_patamar_comum`): com um só PAX sem desnível e lances de alturas diferentes, o patamar fica
  no DFS da ponta comum dos lances (07-ROOFTOP: 1,63 m, antes 1,53 m pela meia altura; o topo do E13 e o pé do E14
  ficavam sem grelha) (D-1677).
- Oráculos: lance do K.9b1 à mão (2,352 × 1,179247642 = 2,773590454 m²); lance L8012 do 06-TIPO conferido com o
  GREFOR (1,066 × 1,08 tf); patamar do ROOFTOP reduzido. Testes: `test_escada_area_inclinada_d1676.py` (4). Os módulos
  com oráculo na projeção (K.9b1, K.9b2, K.9b5, PB.6) usam a fixture `escada_em_projecao`, sem mudar oráculo.
- OBRA-4, escadas (soma dos 12 lances × repetições, tf): acidental 33,66 → 39,31 (TQS 38,61, 101,8 %); permanente
  11,22 → 13,10 (TQS 13,07); PP 73,81 sem mudança (TQS 75,87, com a ADI manual dos degraus na área inclinada).
- OBRA-4, pórtico (ΣFZ, kN, main × ramo × TQS): PP 53 165,5 / 53 184,3 / 52 807,6; permanente 53 070,3 / 53 091,6 /
  52 501,9; acidental 14 723,7 / 14 787,5 / 15 466,7 (95,2 → 95,6 %). O resto da acidental é a sobreposição das
  nervuradas do TQS (D-1076), mantida fora.
- Pendente: resíduo de 1–3 % por lance (o TQS usa a área entre faces no apoio e a largura do contorno); cota do patamar do
  ROOFTOP a conferir no pórtico espacial do TQS.
