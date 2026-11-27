## 27/11/2026 — Pilar inclinado: lançamento no modelador, 3D, pórtico e detalhamento

Pedido do Eng. Rodrigo de 27/11/2026, com o roteiro de lançamento dele. As hipóteses estão em `docs/duvidas/D-576.md`.

**O que mudou:**
- **Modelo.** O `Pilar` ganhou `topo_dx` e `topo_dy`, que são o deslocamento do topo, e o `estiramento` derivado. O
  `LancePilar` ganhou os deslocamentos derivados da base e do topo. O módulo novo é `modelo/pilar_inclinado.py`, que
  trata o eixo, a geometria, o corte horizontal, as pontas e a isenção de interferência. Os derivados se refazem em
  `sincronizar_lances`, em `comandos.aplicar` e em `encadear_cotas`.
- **Planta.** `contorno_do_pilar(..., topo=True)` desenha o corte na planta de cima, onde o pilar chega deslocado. O
  grip de inserção fica na ponta daquela planta. No nascimento, o título vai para o alto à direita, para não cair sobre
  o pilar de baixo.
- **3D.** O inclinado é um prisma oblíquo (`SolidoMalha`). O volume é a área do corte vezes Δz, que é igual à seção
  transversal vezes L.
- **Pórtico.** Os nós seguem o eixo, e só as formas retangular e circular são aceitas (K2-INCLINADO).
- **Interferência.** O C-01 e Pilares › Interferências não acusam o inclinado que nasce em outro pilar.
- **Comandos de domínio.** `lancar_pilar_inclinado` e `mover_ponta_pilar`. Espelhar e girar levam o topo junto.
- **Modelador.** Pilares › Criar › «Pilar inclinado» abre a janela de pavimentos e seção e conduz os cliques pelo
  roteiro do Rodrigo. O Mover do inclinado escolhido leva só a ponta da planta ativa. As Propriedades ganharam os
  deslocamentos do topo.
- **Dimensionamento e detalhe.** O comprimento é o do eixo, ℓ = Δz · L/H. Por pedido do Rodrigo das 23h40, o detalhe é
  desenhado na mesma inclinação do pilar (`pilares/detalhe_inclinado.py`), com os níveis horizontais. Às 23h46 ele pediu que a inclinação siga o lado real do topo em planta (`pilar_inclinado.sentido_no_detalhe`): para a direita ou para a esquerda, pelo sentido de leitura das vigas (23h50). O texto da escala fica vertical (23h49).
- **Teste da fatia 1 de pilares.** Passou a esperar o arranque do D-575, que é a N1.

**Testes:** `tests/test_pilar_inclinado.py`, com o modelo à mão no cabeçalho (H = 6 m, d = 0,80 m, L/H = 1,008850).

**Capturas:** `/mnt/project-files/estructo/pilar-inclinado/`, de 01 a 08.

**Pendências:** os itens «Pendente» da D-576.
