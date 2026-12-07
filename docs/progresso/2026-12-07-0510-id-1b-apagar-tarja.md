## 07/12/2026 — ID.1b: selecionar e apagar a tarja no editor de armaduras

Pedido do Eng. Rodrigo (07/12/2026 00h58 Cuiabá): «no editor de armaduras, permita selecionar e apagar a tarja».

- As tarjas «IGUALADO» (249) e «IMPOSSÍVEL DIMENSIONAR» (244) ficam em nível livre no editor
  (`comandos_documento.niveis_livres_no_editor`) e se selecionam (`selecionavel_no_editor`).
- Delete, «Apagar» da ribbon e do menu: a faixa e o texto dela saem juntos (`partes_da_tarja`: o texto pelo meio dentro
  da faixa), num passo só de desfazer; na planta de lajes com várias tarjas, só a escolhida sai.
- Testes: tests/test_apagar_tarja_editor.py (3, falham sem a mudança); 406 testes do editor passam.
- Capturas: docs/capturas/id-1b-selecionada.png e id-1b-apagada.png.
