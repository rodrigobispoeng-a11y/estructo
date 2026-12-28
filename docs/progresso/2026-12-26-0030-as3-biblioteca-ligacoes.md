## 26/12/2026 — AS.3: biblioteca de ligações do escritório

Da lista de ferramentas do Advance Steel (pedido do Eng. Rodrigo de 25/12/2026): reaproveitar o detalhe de uma ligação em outras obras.

- «Guardar…» no painel da ligação e na lista «Ligações do projeto» leva o detalhe à biblioteca, com nome, observação, tipo, perfis e obra de origem.
- Ao criar uma ligação, o detalhe guardado para os perfis dela entra sozinho. Mudar um valor passa a mandar o painel; outro detalhe se escolhe na lista.
- Várias de uma vez: cada ligação recebe o detalhe dos perfis dela, e as sem detalhe ficam com os valores do painel.
- «Sugerir grupos» e «Criar ligação» também usam a biblioteca. A ligação fica «A dimensionar», com os esforços da obra (D-3540).
- Janela «Biblioteca de ligações» (Edifício metálico): filtro, desenho e medidas do detalhe, ordem, edição, apagar e usar no 3D.
- O arquivo fica na pasta das bibliotecas das Configurações, fora do projeto e do repositório. Arquivo que não se lê nunca é gravado por cima.
- Joelho e cumeeira também: o detalhe vai para uma cobertura de outra inclinação, e o ângulo continua sendo o da obra.
- Não muda o cálculo, nem desenho de concreto armado, protendido ou pré-moldado.

Testes: `tests/test_biblioteca_ligacoes_as3.py`. Capturas: `tools/bench/capturar_as3.py`.

Ok visual do Eng. Rodrigo em 26/12/2026. Pendência: ligação montada à mão guardada como modelo (AS.3b).
