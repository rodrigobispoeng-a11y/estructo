## 25/12/2026 — MET.30d Cortes do mesmo tamanho e propriedades de cada vista no editor das peças metálicas

Pedidos do Eng. Rodrigo de 25/12/2026, 21h07 e 21h09 UTC.

- O corte criado sai na escala do desenho, do tamanho dos que a folha gera; a janela dele não pergunta mais a escala. Antes ela lembrava a escala
  da última vista criada, e os cortes saíam de tamanhos diferentes.
- Com o mouse em cima de uma vista aparece a moldura dela, com as cotas, as marcas e o título; fora disso ela não aparece e não sai no papel.
- Botão direito na moldura, ou no espaço vazio dentro dela: «Propriedades da vista», com título, escala e escala escrita embaixo do título. Na
  vista criada no editor, também as cotas, as linhas encobertas e até onde o corte vê. Em cima de um objeto, o mesmo item fica no menu dele.
- A escala vale para qualquer vista, também as da folha: só a peça muda de tamanho; textos, cotas e setas ficam com a medida de papel. A vista que
  cresce por cima de outra vai para o lado. Tudo num passo de desfazer, e o «Refazer do modelo» mantém a escala e o título.
- Código: `aplicacoes/metalica_propriedades.py` (novo), `metalica_refazer.py` (`ampliadas`, `trocas`), `desenho2d/metalica_vista.py`,
  `folha/editor_metalica.py`, `janelas/desenho_metalica.py`.
- Os desenhos gerados não mudam.

Oráculos à mão: o corte A da VG1 (165 × 340 mm) em 1:2 num desenho 1:5 mede 412,5 × 850. Capturas por `tools/bench/capturar_met30d.py`.

Revisão independente: 7 achados, todos corrigidos e com teste (as tags voltam ao lugar quando a escala vai e volta; o detalhe de um corte que muda
de escala mostra a mesma região; se o modelo mudou, a janela pergunta antes; a janela não arredonda o que não se mexeu).

**Pendências:** ao trocar a escala do desenho inteiro, o texto solto ou a chamada movida pode mudar alguns milímetros de lugar no refazer (já era assim).
