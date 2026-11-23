# 2026-11-23 01h45 UTC: abas «Diagrama N, M, 1/r» e «Tensão nas armaduras (ELS)» no visualizador do pilar

Pedido do Eng. Rodrigo (22/11/2026, 21h15 Cuiabá), com a tela «Análise de uma seção» do TQS.

- `estructo/pilares/analise_secao.py` (sem Qt): curvas com 0,85·fcd (N) e 1,10·fcd (N/γf3, D-223), ponto B, (EI)sec e
  κ pela `rigidez_secante` (15.3.1); tensões nas barras em serviço no estádio II (17.3.3.2) com Ecs da 8.2.8 como
  padrão, tração positiva.
- `estructo_ui/pilares/analise_abas.py`: as duas abas, calculadas só quando a aba abre ou no «Calcular»; entram no
  `VisualizadorInteracao` (também no «Efeitos locais» do editor).

Testes: tests/test_analise_secao_pilar.py (oráculos à mão: compressão centrada e flexão simples no estádio II; MRd
pelo diagrama retangular). Capturas ARM-diagrama-nm1r.png e ARM-tensao-servico.png.
