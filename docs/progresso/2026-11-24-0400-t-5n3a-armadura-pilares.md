## 24/11/2026 04h00 UTC — T.5N3a Armadura do pilar importada do desenho do TQS

- `estructo/tqs/dwg_ferros.py`: ferro poligonal (código 4, estribo e grampo do pilar) com os vértices; linha de
  distribuição (código 5); o espaçamento da faixa passa a ser lido 0x88 bytes antes do fim do registro (igual nas
  vigas; na faixa do pilar o registro é maior que o declarado).
- `estructo/tqs/armadura_pilares.py`: `mapa_de_pilares` (NUMPIL.DAT → `<projeto>01<nn>.DWG`), `ler_pilar`,
  `dados_do_pilar` (posições, faixas, números dos pisos e cobrimento) e `armacao_importada` (posições com os números
  do TQS; lance pelo piso escrito no desenho; barras, bitola, estribo, espaçamento e arranjo do lance trocados pelos do
  TQS; lance sem desenho fica com a armação do Estructo).
- `Pilar.armadura_tqs`; `pilares_do_modelo._armados` usa a armadura importada e o cobrimento do desenho do TQS;
  `edificio_pasta.armaduras_dos_pilares` lê a pasta PILAR na importação.
- Mod-Padrão: os 12 pilares importados e detalhados (capturas do P1, P3 e P5 em
  /mnt/project-files/estructo/importar-tqs/9-pilar-*.png). Grampo de topo, arranque e arranjo em D-525.
- Testes: `tests/test_tqs_armadura_pilares.py` (5, arquivos e dados sintéticos).
- Pendente: conferência com as capturas do TQS do P1 (pedidas), T.5N3b blocos e sapatas, T.5N3c lajes, T.5N3d trava
  no editor do pilar.
