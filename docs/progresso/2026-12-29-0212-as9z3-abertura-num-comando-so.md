## 29/12/2026 — AS.9z3: abertura num comando só, por retângulo ou poligonal

Pedido do Eng. Rodrigo de 29/12/2026: um comando exclusivo para criar aberturas num plano de fechamento, por retângulo ou poligonal fechada.

- «Abertura» substitui os três comandos (porta ou janela, na cobertura e no piso). O programa acha o que está embaixo do vão: parede, piso metálico, laje de painéis ou cobertura.
- Na parede, o vão pode ser poligonal: a telha e o arremate são recortados pelo contorno, e a verga, o peitoril e as ombreiras ficam em volta dele (D-4134).
- Num plano de trabalho afastado, o vão vai para a linha da parede mais próxima.
- A vista de trabalho passa a mostrar, tracejado, o contorno dos vãos.
- O contorno de quatro vértices que se cruza deixa de passar por retângulo, também no fechamento.

Testes: `tests/test_abertura_unica_as9z3.py`, com área, perímetro, peso e vento à mão. Capturas e GIF: `tools/bench/capturar_as9z3.py`.

Revisão: os parafusos da verga e do peitoril passam a contar a telha em balanço até o polígono e a pressão certa com a folha «Nos lados»; o arremate do pé desconta só o que o vão abre no pé.

Pendente: calha, rufo e cumeeira escolhendo as telhas.
