## 25/12/2026 — IU.LM1: layers do modelador por tipo de elemento e caixa de layers

- Pedido do Eng. Rodrigo: um layer para cada tipo de elemento, com uma caixa para ocultar, reexibir e congelar como no AutoCAD; as macros põem cada peça no
  layer da função, e a função escolhida na peça decide o layer dela.
- 48 layers em cinco grupos (concreto, fundações, aço, cargas, anotação). O layer não é gravado na peça: sai do tipo e, na barra de aço, da função; trocar a
  função ou pôr um perfil de aço no pilar ou na viga troca o layer. O pilar treliçado tem dois: banzos e travejamento.
- Oculto não aparece, não dá captura e não se escolhe. Congelado também sai do enquadrar da planta, e «Reexibir todos» não o traz. Bloqueado aparece
  esmaecido na planta, dá captura e não se escolhe, altera ou apaga; o comando que mexeria nele é recusado com o nome do layer.
- Caixa em Modelo › Layers e Ver › Layers; o menu do botão direito age no layer do elemento escolhido; a barra de estado diz quantos estão fora.
- O estado fica nas preferências, por edifício. Pranchas, Ctrl+P, DXF e cálculo não mudam: saem completos, com os layers do escritório.
- Com tudo ligado o desenho segue o caminho de antes; com layer oculto, o redesenho por partes continua valendo.
- Teste: `tests/test_layers_modelador.py`; capturas por `tools/bench/capturar_lm1.py`.
