## 24/11/2026 07h00 UTC — T.5N3b1 Armadura dos blocos de 2 estacas pelo desenho do TQS

- `estructo/tqs/armadura_blocos.py`: `mapa_de_blocos` (NOMBLOF.DAT → `<projeto>B<nnn>.DWG`), `ler_bloco` e
  `armacao_importada` (bloco de 2 estacas: anel da pele, tirante, superior e estribos verticais com os números do TQS;
  os demais levantam `ForaDoDominio` e ficam com a armação do Estructo, com aviso, D-527).
- `BlocoEstacas.armadura_tqs`; `blocos_do_modelo._armados` usa a armação importada; `edificio_pasta.armaduras_dos_blocos`
  lê a pasta FUNDAC na importação.
- Importação dos blocos: sistema local no do arranjo (as 2 estacas ao longo do x local, como o lançamento do
  Estructo), para o B2/B3/B10–B12 do Mod-Padrão (estacas em y) caberem no detalhe de 2 estacas.
- Mod-Padrão: B1, B2, B3, B10, B11 e B12 com a armação do TQS (captura do B1 e do B2 em
  /mnt/project-files/estructo/importar-tqs/13-blocos-B1-B2-armadura-do-tqs.png).
- Testes: `tests/test_tqs_armadura_blocos.py` (4) e o giro em `tests/test_tqs_blocos_ldf.py`.
- Pendente: blocos de 3 e 4 estacas (T.5N3b2), conferência com as capturas do B1 e do B4 do TQS.
