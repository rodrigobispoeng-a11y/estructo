## 25/12/2026 — TK.3c: pilar inclinado e escada helicoidal no Tekla

**O que mudou**
- «Enviar ao Tekla» leva o pilar inclinado e a escada helicoidal; «Importar» e «Atualizar pelo Tekla» trazem os dois de volta (D-3330).
- Correção: o pilar movido no Tekla com inserção de canto voltava com o centro no lugar do canto. Agora volta o deslocamento.

**Oráculo** (`tests/test_tekla_inclinados.py`): volumes e cotas calculados à mão, e a ida e a volta com a leitura simulada.

**Conferido no Tekla 2025** (`tools/bench/tekla_inclinados.py`, 25/12): 5 pilares e 2 escadas, 186 peças. Foram, foram reenviados e voltaram com os
campos iguais, e o atualizar disse «nada mudou». Volumes iguais em 0,0001 m³ no retangular e na escada. O circular dá 0,5 % a menos no Tekla, que desenha o
círculo com lados retos; o perfil W, 3,4 % a mais. No eixo quebrado por lance o Tekla dá o valor exato, 0,8568 m³, e o sólido daqui 0,5 % a menos.

**Pendências**
- A laje nervurada de volta com o tipo dela virou a TK.3e.
