# 20/12/2026 04h30 UTC — LY.2 a LY.4: layers das pranchas de armação, eixos no PDF e X dos vazios

Pedidos do Eng. Rodrigo na thread «Ajustar o formato de exportação das plantas» (20/12, 03h15–03h51 UTC).

- LY.2: o DXF de toda folha com vistas (fundações, sapatas, pilares, vigas, lajes) sai com a tabela de 83 layers das
  pranchas de armação do escritório (iguais nas seis pranchas enviadas), na ordem, cores, tipos de linha e espessura
  «Padrão» do modelo; só no arquivo, com `camadas_do_escritorio` ligado.
- LY.3: eixos tracejados no PDF da planta (escala de papel também pela layer); no arquivo entregue os tipos de linha
  do modelo do escritório e o $LTSCALE na razão dele.
- LY.4: X do vazio recortado no vão; comando Lajes › «Tipo do vazio» (nome no quadro, X interrompido; «Não é vazio»
  sem X só na emissão). Cartão: vazio sem tipo mantém o X.
- Testes: tests/test_layers_escritorio_dxf.py (LY.2/LY.3) e tests/test_tipo_vazio_d2391.py; lote de 87 arquivos de
  PDF/DXF/emissão e 74 de planta, vazios e ribbon verdes.
- Capturas: docs/capturas/ly-3-eixos-pdf.png, docs/capturas/ly-4-vazios.png.
- Dúvida: D-2391.
- Pendente: ok visual do Eng. Rodrigo (PR #1831 em rascunho).
