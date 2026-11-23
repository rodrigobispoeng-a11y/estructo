# 2026-11-23 01h25 UTC: «Verificar seção» e «Efeitos locais» no grupo Pilar do editor

Pedido do Eng. Rodrigo (22/11/2026, 21h13 Cuiabá), com as telas do TQS (Cálculo → Verificar seção, Efeitos locais).

O que mudou
- `estructo/pilares/verificar_secao.py` (sem Qt): as barras do lance como estão no desenho (as do detalhe com o eixo
  real gravado em `barras_secao`, as apagadas saem, os círculos acrescentados no editor entram; D-514) e a verificação
  com a seção do dimensionamento: As,mín (17.3.5.3.1), As,máx (17.3.5.3.2) e Sd/Rd com N constante (D-224) em cada
  caso, com Md,tot. Relatório na ordem do TQS (concreto, aço, resultado, lista de casos em tf e tf·m).
- Botões «Verificar seção» (relatório em fonte fixa) e «Efeitos locais» (o `VisualizadorInteracao`: superfície 3D,
  Mx-My no N do caso, N-M, tensões na seção) no grupo Pilar. `JanelaPrincipal.lance_processado`.
- `pilar_detalhe`: `barras_secao` com x, y reais, dx, dy desenhados e φ; `nascem_secao` (⌀ do lance de cima, fora).

Testes: tests/test_verificar_secao_pilar.py (oráculos à mão: As,mín 4,00 cm²; Sd/Rd pelo diagrama retangular com 6 e
com 4 barras; ferro em corte acrescentado) e as fatias de pilares.

Pendências: diagrama N, M, 1/r e tensão nas armaduras em serviço no visualizador (as outras abas da tela do TQS).
