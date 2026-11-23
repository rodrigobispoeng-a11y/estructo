## 23/11/2026 00h40 UTC — Cargas: «CD» abaixo do título da laje

- Pedido do Eng. Rodrigo (22/11 20h22, Cuiabá): o texto da carga por área («CD g/q tf/m2») sai do canto inferior direito
  e fica logo abaixo do título e da dimensão da laje, centrado no título (`VistaPlanta._ponto_texto_carga_laje`). Título
  escondido: volta ao lugar antigo.
- A marca de nível automática da laje carregada desce 4 mm de papel (`MARCA_NIVEL_DESCE_COM_CARGA_MM`) para não cruzar
  com o «CD»; marca gravada pelo usuário não muda.
- Testes em `tests/test_cargas_pontuais_tela.py`; captura `docs/capturas/cargas-cd-abaixo-titulo.png`.
