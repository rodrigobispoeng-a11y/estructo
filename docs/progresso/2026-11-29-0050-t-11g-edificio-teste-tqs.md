## 29/11/2026 — T.11g: edifício de teste e tipos de análise na ponte para as rodadas de validação no TQS

- Pedido do Eng. Rodrigo (29/11/2026, 00h40 e 00h42 Cuiabá): fazer as rodadas que faltam para fechar os itens que
  dependem do TQS, com um edifício de teste próprio, podendo mudar os tipos de análise.
- `tools/edificio_teste_tqs.py`, parte 1: malha 5 × 3 do CT-D4, 24 m de altura. Piso 1 com laje lisa. P6 pilar-parede,
  P1 em L e P5 em U. Seção reduzida no Tipo. Viga em X sem apoio escolhido (D-991). Cargas redondas em tf/m². Vento
  com Ca de teste e ações horizontais ligadas.
- Ponte: o pacote de ida leva os tipos de análise do projeto (`ida.analise`): ações horizontais, vento com o Ca de cada
  caso e o critério do P-Δ. A montagem liga no TQS o mesmo vento (`SetWindLoadParametersNBR`, `SetWindLoadCase`) e o
  P-Δ (`model.secondOrderEfect`). Pilar em L, U, T ou polígono vai como `COLUMNTYPE_P`, com os vértices relativos ao
  centro (hipótese D-681).
- R1 (edifício-exemplo): pela soma das cargas verticais, o TQS usou 0,10 e 0,15 tf/m² no lugar de 0,102 e 0,153. A
  montagem agora avisa a carga de laje que o TQS arredonda.
- Testes: `tests/test_edificio_teste_tqs.py`, `tests/test_tqs_montar.py` (vento, P-Δ, pilar poligonal, arredondamento) e
  `tests/test_tqs_ida.py` (tipos de análise).
