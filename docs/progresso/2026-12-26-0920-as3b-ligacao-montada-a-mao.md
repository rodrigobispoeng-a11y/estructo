## 26/12/2026 — AS.3b: ligação montada à mão guardada na biblioteca

Pedido do Eng. Rodrigo de 25/12/2026 (ferramentas do Advance Steel), continuação da AS.3.

- «Guardar ligação», na barra das peças da vista de trabalho: da chapa escolhida saem os parafusos, as chapas presas por eles, as soldas e os perfis, e o conjunto
  vai para a biblioteca do escritório como um detalhe «Montada à mão» (D-3543).
- «Montada à mão», na barra das ligações: escolhidos os perfis, o detalhe guardado para eles entra sozinho em todos os nós em que cabe, nos dois lados do pilar e
  em todos os pisos, girado ou espelhado se preciso. A ponta do perfil é cortada ou esticada como no modelo (D-3542).
- Depois de criada é uma ligação como as outras: se refaz quando a peça muda, copia-se com vínculo, desfaz-se e vai no arquivo do projeto. Não tem cálculo próprio
  (D-3544).
- O enrijecedor do pilar comum às vigas dos dois lados é um só (D-3546).
- Peças que ainda não entram: D-3545.

Testes: `tests/test_ligacao_montada_as3b.py`, com posições calculadas à mão e com a comparação entre o detalhe guardado como peças soltas e a macro da MET.28 feita
direto no nó de destino. Capturas: `tools/bench/capturar_as3b.py`.

Primeira revisão independente: reprovou por chapas comuns aos dois lados do pilar repetidas, ligação espelhada que trocava de lado ao se refazer, pilar que muda de
perfil atrás dos parafusos, nó achado duas vezes entre perfis iguais e modelo só de parafusos repetido no próprio nó. Corrigidos, cada um com teste.
A segunda e a terceira reprovaram pela chapa comum a duas ligações: faltava a solda da segunda viga, mover ou copiar o pilar com uma só das vigas perdia os
enrijecedores, e o ajuste manual de uma chapa se desfazia. A ligação passou a guardar quais chapas de outra ela usa (`comuns`) e só se refaz quando uma sai do
lugar sem a outra.

Pendências: AS.3c, o detalhe diferente de cada lado do pilar na biblioteca; botão da biblioteca na ribbon da metálica quando ela estiver na main.

Telas aprovadas pelo Eng. Rodrigo em 26/12/2026, pelas capturas do #2616.
