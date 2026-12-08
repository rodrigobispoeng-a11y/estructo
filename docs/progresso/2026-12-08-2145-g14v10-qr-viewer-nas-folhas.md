## 08/12/2026 — G14V.10 QR do viewer publicado nas folhas já geradas e dentro do viewer

- Achado da G14V.9: o bloco do Viewer 3D guarda o QR do momento em que a folha 001 foi gerada; publicar o viewer
  depois só trocava o link nos critérios, e a folha seguia com o lugar vazio. E o viewer embutia o PDF da pasta sem o QR.
- `perspectivas_folha.ligar_qr_dos_documentos`: refaz o bloco do Viewer (e o QR antigo G.10b4) com o link, num comando
  de domínio (uma ação no desfazer); o bloco tem o mesmo tamanho com ou sem link, a vista não sai do lugar.
- `emitir.regravar_na_pasta`: regrava por cima só os arquivos (DXF/PDF) das folhas que já estão na pasta com o nome da
  emissão (mesma revisão). «Gerar viewer»: com QR novo, regrava a folha 001 da pasta e publica o viewer de novo com o
  mesmo código de link; com tudo em dia, uma passada só.
- `tools/conferir_viewer_site.py` segue a ordem do escritório (folha emitida antes do viewer). Rodada no notebook
  (08/12 21h35 UTC): tudo confere; QR do PDF regravado lido a 300 dpi leva ao link; o viewer publicado leva essa folha.
- Testes: tests/test_viewer_qr_folhas.py (oráculo: trechos escuros da matriz do QR contados à mão).
