## 26/12/2026 — MET.25h: chapa de reforço no pilar variável e força das mesas

- A chapa de reforço com as bordas na inclinação das mesas do pilar de altura variável conta no cortante da alma (D-3921). Antes ela era ignorada, sem aviso.
- O relatório «Perfis de aço» ganhou o quadro «Força das mesas das vigas nos pilares»: a força de cada mesa contra a mesa e a alma do pilar sem enrijecedor (NBR 8800:2024, 5.7.2 a
  5.7.6; D-3923). O que não atende vai para a Central com o código MET-06, e o que fica sem conta, com o MET-07. Antes, o nó sem enrijecedor passava sem esta verificação.
- A chapa de reforço conta contra a instabilidade da alma empurrada pelas duas mesas (5.7.6.4; D-3922), também no desconto da solda do enrijecedor.
- Corrige a alma esbelta do pilar de altura variável, que entrava com a ponta mais baixa do painel mesmo quando a mais alta resiste menos.
- A solda do enrijecedor traz a força da mesa também quando a chapa é a peça principal dela. Antes saía «Sem esforço».

Revisão independente: reprovada na 1ª rodada (a mesa de cima sumia no pilar lançado até o eixo da viga, e a força sumia em dois arranjos de enrijecedor). Os achados foram corrigidos, com teste.

Testes: `tests/test_reforco_da_alma_met25h.py`, com as contas à mão.

Obras já processadas: processe de novo as «Estruturas metálicas». Nós que atendiam podem sair «Não atende» por falta de enrijecedor.

Pendências: chapa de topo do pilar como enrijecedor da mesa de cima; mísula na força das mesas; macro que lança a chapa de reforço no 3D.

AGUARDA VALIDAÇÃO: o ok visual do quadro novo do relatório.
