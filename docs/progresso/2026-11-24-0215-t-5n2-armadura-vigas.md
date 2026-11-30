## 24/11/2026 02h15 UTC — T.5N2 Armadura do TQS na viga importada

- `estructo/tqs/armadura_vigas.py`: `mapa_de_vigas` (NOMVIG.DAT → DWG), `ler_viga`, `dados_da_viga` (forma gravável) e
  `armacao_importada` (barras, estribos por faixa, grampos de ancoragem, com os números de posição do TQS). Origem da
  elevação no eixo do primeiro apoio (conferido no Mod-Padrão); aviso se os estribos não começam na face do Estructo.
- `Viga.armadura_tqs` gravada no arquivo; `vigas.processamento` usa a armação do TQS no lugar da calculada (o
  dimensionamento continua sendo feito); «Juntar ferros» não se aplica à importada.
- Janela «Importar do TQS»: caixa «Importar a armadura das vigas dos desenhos do TQS», marcada por padrão.
- Mod-Padrão: 9 vigas do Tipo com armadura (V10 sem desenho no TQS). V1 e V8 no editor do Estructo batem com o TQS em
  todas as posições; estribo C=91 no Estructo e 93 no TQS (ponta de 135°, D-524).
- V2, V3, V6 e V7 não processam por um erro do cálculo de torção do Estructo (A/u maior que bw − 2c1 com bw = 14),
  anterior a este item; a armadura delas fica gravada e aparece quando o cálculo fechar.
- Testes: `tests/test_tqs_armadura_vigas.py` (7). Capturas em
  `/mnt/project-files/estructo/importar-tqs/7-V*-estructo-x-tqs.png`.
