## 04/12/2026 — IU.F5 Caixa de seleção e clique instantâneo no editor da folha

- Pedidos do Eng. Rodrigo: «adicione caixa de seleção no editor de planta de emissão» e «a interface do Estructo deve
  ser extremamente fluida».
- Caixa de seleção como no CAD: no vazio, arrastar abre a caixa; da esquerda para a direita (contorno contínuo) pega
  só o desenho inteiro dentro, da direita para a esquerda (tracejado) pega o que a caixa toca; Shift soma ou tira;
  clique no vazio e Esc limpam. Com vários selecionados, arrastar move todos e Delete tira todos, cada um numa ação só
  do desfazer (uma confirmação, com a lista dos que ficam fora da emissão).
- Fluidez: selecionar só repinta o quadro e o nome (antes refazia a folha inteira, ~0,5 s por clique no arquivo do
  Eng. Rodrigo; agora ~10 ms). O desenho de cada documento convertido para o Qt é guardado e volta no redesenho
  (mover, inserir), só refeito quando o documento muda.
- Teste: `tests/test_folha_caixa_selecao_04_12.py`. Captura: `docs/capturas/iu-f5-caixa-selecao.png`.
