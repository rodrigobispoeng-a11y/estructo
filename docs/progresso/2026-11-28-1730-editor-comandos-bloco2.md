## 28/11/2026 — Editor de armaduras: bloco 2 de comandos iguais ao TQS V26

Pedido do coordenador da thread «TQS vs ESTRUCTO» (fila do MAPA-COMANDOS, itens 8 a 10), sem esperar o #717.

- **Duplicar na camada** (viga): região do ferro, prévia das camadas ±1 e ±2 em laranja tracejado, a cópia nasce no
  x clicado com o mesmo reto (`juncao.duplicar(x0=...)`). `tests/test_duplicar_camada_tqs.py`.
- **Estribo pelas barras** (pilar): clique, W/C (janela), R remove, A adiciona, P anterior, Enter; o estribo fechado
  em volta das barras vira posição própria na camada do estribo do lance; duas barras numa linha viram grampo.
  Oráculo à mão no P1 50×20 (23,5 × 15, C = 94; TQS 24 × 15, C = 93). `tests/test_estribo_pelas_barras_tqs.py`.
- **Bloco: aba «Armadura longitudinal»** (2 estacas, D-429): corte A-A inferior e superior com quantidade, bitola
  (lista e ▲▼), espaçamento, raio, As,calc e As,efet. Trocar a bitola refaz quantidade e espaçamento para
  As,efet ≥ As,calc; o pedido vai ao bloco (`BlocoEstacas.armadura_editor`, com desfazer, também nos igualados) e o
  detalhe se refaz renumerado. Regra do espaçamento em D-720 (hipótese que reproduz o par do B3 do TQS).
  `tests/test_bloco_painel_longitudinal_tqs.py` (oráculo: B3 do TQS e BE25 à mão).

Capturas: `docs/capturas/editor-duplicar-camada-tqs.png`, `editor-pilar-estribo-pelas-barras.png`,
`editor-bloco-armadura-longitudinal.png`. Só os testes dos itens; suíte e `pronto` depois do ok visual.

Pendências: painel nos outros arranjos de bloco (maior, poligonal); abas Lateral/pele e Edição de arranque; D-720 a
confirmar com um terceiro par lido no TQS.
