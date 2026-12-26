## 26/12/2026 — MET.25d: solda do enrijecedor com o desconto do pilar

- A solda do enrijecedor recebe só o que a força da mesa da viga passa da resistência do pilar sem enrijecedor (NBR 8800:2024, 5.7.2 a 5.7.6 e 5.7.9; D-3414). Se o pilar
  resiste sozinho, a solda fica «Sem esforço», com o motivo.
- A viga de altura variável entra na conta, com a altura que tem na face do pilar (D-3415).
- A nota da solda na aba «Soldas» diz o que foi descontado ou por que não se descontou. Nenhum desenho muda.

Testes: `tests/test_aco_forcas_localizadas_met25d.py` e `tests/test_soldas_do_modelo_met25b.py`, com as contas à mão.

O teste da MET.25c usava 209,8 kN na mesa, menos que os 224,4 kN que o HP 250 × 62,0 resiste sozinho. Esse caso virou o da dispensa, e o da solda passou a 409,6 kN.

Pendência: soldas no mapa de cores do 3D (MET.25e).
