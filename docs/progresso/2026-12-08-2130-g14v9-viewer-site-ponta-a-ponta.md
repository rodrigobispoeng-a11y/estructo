## 08/12/2026 — G14V.9 viewer publicado no site, conferido de ponta a ponta

- Pedido do Eng. Rodrigo (08/12): voltar à publicação do viewer 3D no site (D-940) e ligar o link ao QR do bloco do
  Viewer 3D da folha 001 (EO.1, #1123).
- `tools/conferir_viewer_site.py`: na janela principal fora da tela, «Gerar viewer» (publica com a senha
  ESTRUCTO_VIEWER_TOKEN do computador), baixa o link e compara o SHA-256 com o arquivo local, confere o
  `X-Robots-Tag: noindex`, o link nos critérios das perspectivas, gera só a folha de perspectivas, emite o PDF e confere
  o QR do bloco do Viewer (leitura do QR com OpenCV, quando houver). A senha nunca é impressa nem gravada.
- Rodada no notebook (08/12 21h25 UTC, edifício-exemplo completo, main 9715b84): publicou em 7 s (viewer 0,72 MB),
  o site serve o mesmo arquivo, sem indexação, link nos critérios, folha 001 com o bloco do Viewer e o QR; o QR lido no
  PDF a 300 dpi leva ao link. O link abre o viewer no navegador (Modelo 3D, Pranchas, Projeto).
- Testes: tests/test_conferir_viewer_site.py (sem rede).
- Pendente: o viewer embute as folhas PDF da pasta no momento em que é gerado; a folha 001 com o QR só entra no viewer
  depois de emitida, numa 2ª geração (o código do link é o mesmo, o QR não muda). Fila: G14V.10 gerar e publicar em
  duas passadas sozinho; G14V.6 desempenho.
