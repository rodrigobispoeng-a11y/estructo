# ADR-0020 — Kernel das operações booleanas da volumetria
Estado: Proposto; em uso por ordem do Eng. Rodrigo de 23/12/2026 («prossiga sem parar adotando as recomendações sem
minha intervenção; ao final eu verifico»), à espera da conferência final | Data: 23/12/2026 | Gate: G03

## Problema
União, diferença e interseção de sólidos (N.5) esperavam a escolha do kernel geométrico. O pyclipper, já em uso, só opera
polígonos no plano: não corta um cilindro inclinado, um cone ou um rebaixo a meia altura.

## Alternativas consideradas
1. **manifold3d 4.0.0** (Apache-2.0): malhas fechadas; o resultado é sempre malha fechada; só depende do numpy; wheel de
   1,2 MB para Windows e Python 3.13. Curvas entram como polígonos de muitos lados.
2. Open CASCADE (cadquery-ocp, LGPL-2.1): superfícies exatas e STEP, mas acrescenta centenas de MB ao instalador e
   outra dependência grande de licença LGPL.
3. Gmsh ou CGAL: GPL na parte das booleanas; fora pela regra de licenças.
4. Booleanas do VTK, já instalado: falham com faces coplanares, o caso mais comum aqui (peças encostadas).

## Escolha proposta
Alternativa 1, só para a volumetria (`estructo/geometria/booleanas.py`). O sólido «Composto» guarda os de origem e a
operação; a malha é calculada quando precisa e fica em memória. No IFC sai a malha fechada (`IfcTriangulatedFaceSet`):
a árvore `IfcBooleanResult` guardaria a operação, mas nem todo programa de coordenação a lê.

## Consequências
- Volume de peça curva é aproximado: 384 lados no cálculo (erro de 0,0045 % no cilindro), 48 no desenho e no IFC (D-2710).
- Sem o módulo instalado, o composto fica sem desenho e a consistência diz o que falta; o resto do programa não muda.
- A estrutura (pilares, vigas, lajes) continua com os recortes próprios; este ADR não os altera.

## Condição de revisão
Necessidade de superfícies curvas exatas (STEP) ou de arredondamento de arestas, que pediria o Open CASCADE.
