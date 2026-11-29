## 28/11/2026 — P.6d5: punção do pilar com viga chegando (D-491)

- Numeração: os commits saíram como «P.6d4»/«P.6d4b», mas P.6d4 do ROADMAP é o caso comparativo com o CalcPunc; o item
  é o P.6d5.
- O que mudou (`estructo/puncao/do_modelo.py`): `faces_com_viga`, `tratamento_vigas` e `posicao_com_vigas` portam a
  regra do CalcPunc (D43, D54, D55); `esforcos_do_pilar(..., vigas)` tira da reação o cortante das vigas no nó (D-491
  item 5, recomendação adotada, cartão aberto); `PuncaoPilar.ok` aceita o pilar sem armadura de punção (D54).
- Testes: 5 novos (regra aplicada à mão ao P5 40 × 30; equilíbrio do nó). Punção do modelo e do desenho: 26 passaram.
- Capturas: /mnt/project-files/estructo/puncao-fatia2/. Pendente: ok visual do Eng. Rodrigo.
