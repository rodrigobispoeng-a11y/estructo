## 22/11/2026 — Marcador de erro na planta com linha de chamada

Pedido do Eng. Rodrigo (22/11, 18h17 Cuiabá): «ao mostrar o erro na planta, crie uma linha com a origem apontando o erro
na planta».

O que mudou: o marcador da consistência e da Central na planta (`planta/vista.py`, `_desenhar_marcadores`) virou um
ponto cheio no lugar exato do erro, uma linha de chamada até o balão «!» afastado (36 px de tela para cima e à direita,
fixos com o zoom) e o código do erro (C-04, VIG-01…) ao lado do balão. O balão não cobre mais o elemento; o clique no
ponto, na linha ou no balão escolhe o elemento como antes; a dica traz o código e a mensagem. O 3D não mudou.

Testes: `tests/test_marcadores_consistencia.py::test_marcador_com_linha_de_chamada_ate_o_erro`.

Pendências: marcadores muito próximos podem sobrepor os balões (afastamento fixo).
