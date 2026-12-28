## 26/12/2026 — AS.9b Prancha de telhamento

- Planta de cada cobertura e vista de cada parede: chapas com as marcas da lista, apoios, eixos, cotas, vãos, arremates, caimento e marcas dos cortes. Ao
  lado, quadros de chapas e arremates, resumo e notas.
- Cortes 1:10 tirados do modelo, chapas recortadas com as medidas para cortar e a lista de telhas e painéis na emissão. Tudo entra no «Gerar detalhamento».
- Na lista, as recortadas de forma diferente ou de mão trocada deixaram de dividir a marca, e os comprimentos passaram a sair em mm (D-3586).
- Oráculos: contas à mão no teste. Testes: `tests/test_prancha_telhamento_as9b.py`. Capturas: `docs/capturas/AS.9b-*.png` (`tools/bench/capturar_as9b.py`).
- Revisão independente: reprovou a cota dos apoios da área de pé fora da cota zero, o lado escrito nas recortadas da telha por dentro, o corte lateral
  sem a terça, os contornos de mesmo perímetro com a mesma marca, a área inclinada cotada em projeção, a recortada desenhada pela primeira do grupo e o canto da
  outra parede. Corrigidos com teste, menos a escolha da maior recortada, que é direta.

Pendências: aberturas na cobertura (AS.9d); suporte da terça e da longarina no 3D e nos cortes; os elementos destes desenhos na lista de emissão (LF.2).
