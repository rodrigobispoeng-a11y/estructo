## 10/12/2026 — P.4e3d3: nervuras realistas nas barras do 3D, só de perto

Pedido do Eng. Rodrigo (thread «ARMADURA REALISTA NO 3D»): barras com nervuras realistas, aparentes só quando o zoom
chega perto, sem pesar a fluidez em obras grandes.

- `estructo/colisao/nervuras.py` (sem Qt): malha nervurada CA-50 (2 longitudinais + transversais oblíquas em crescente,
  inclinações opostas) e CA-60 entalhada; eixo varrido com o mesmo `cena.eixo_de_exibicao` do tubo liso; trechos de
  25 cm que emendam sem degrau; escolha vetorizada pela câmera (`no_alcance`, `escolher`): no campo de visão, passo na
  tela ≥ 3 px, do mais perto ao mais longe até 1,5 milhão de triângulos. Obra grande: o corte é pela caixa de cada
  barra; eixo e trechos só das barras perto, guardados.
- `RendererVTK`: camada `lote_nervuras` por cima do tubo liso (núcleo 0,4 % maior, sem briga de profundidade), cor e
  material da barra, escolha pelo clique (o id é o da barra), corte aplicado; selecionada, escondida ou translúcida fica
  lisa. Malha nova limitada a 60 ms por quadro (o resto no quadro seguinte).
- `Vista3D`: a camada só é refeita 120 ms depois que a câmera para; nunca durante o arrasto.
- Janela Ferros em 3D: `definir_nervuras(sessao.barras)` ao carregar.
- Testes: `tests/test_nervuras_barras.py` (raios, passo, defasagem, passo na tela à mão, emenda e casca fechada,
  escolha e orçamento, 20 000 barras, camada no renderer). Capturas `docs/capturas/P.4e3d3-nervuras-*.png`.
- Pendências: D-1640 (forma adotada, aguarda o ok visual); nervuras no render (Mitsuba) e no viewer web ficam para
  depois do ok.
