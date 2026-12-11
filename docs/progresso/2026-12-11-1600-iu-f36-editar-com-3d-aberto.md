## 11/12/2026 — IU.F36 editar com o 3D aberto

- Fila da fluidez (HANDOFF, item a): «`marcar_emendas` respeitar o `somente` no `Cena3D.aplicar`». Medido no OBRA-7
  (nuvem, `Cena3D` com renderer nulo): o `somente` já chegava (só os elementos refeitos entram em `saida`); o peso era
  outro: um pilar movido refaz as 4 lajes nervuradas que ele fura, e as emendas delas testavam cada lado de cada uma das
  ~1.300 cubetas contra o vizinho e percorriam todos os furos do vizinho no ponto de dentro (`_dentro`, 9,7 milhões de
  `ponto_no_poligono`). Mover pilar 7,4–8,6 s, desfazer 7,2–9,4 s; mover viga 0,2 s.
- `encontros.marcar_emendas`: lados de p contra os de cada vizinho q em matriz (as mesmas comparações de caixa de
  `_sobre_um_lado`, `_contido` só nos pares que passam) e `_dentro_varios` com os furos de q triados pela caixa com a
  folga de 2·TOL do `ponto_no_poligono` (fora dela a resposta já era FORA). `_pedacos`: anéis do Clipper em metros de
  uma vez (divisão float64 do numpy = `x / ESCALA` do Python, conferido em 200 mil inteiros).
- Achado: a edição dava prismas diferentes de abrir o projeto de novo (furos das nervuradas em outra ordem, mesma
  geometria), também depois do desfazer. Causa: `Cena3D.aplicar` tirava o elemento e o punha no fim do dicionário, e a
  ordem dos cortadores muda a ordem dos furos do Clipper. Agora o elemento fica no lugar.
- Conferido no OBRA-7: `carregar` igual à main prisma a prisma; depois de mover/desfazer pilar e viga, a cena é igual
  a abrir de novo (na main, 4 prismas diferentes) e o desfazer volta à cena do começo. Mover pilar 1,2–1,8 s,
  desfazer 1,2–2,8 s (máquina da nuvem com ruído), mover viga 0,1 s.
- Testes: `tests/test_cena3d_edicao_igual_abrir_iuf36.py` (mover e desfazer cada pilar = abrir de novo; ordem dos
  elementos; `_pedacos` contra a conversão anel a anel) e o oráculo de antes das emendas em
  `test_abrir_obra_grande_iuf27.py`; 1.257 testes do 3D passando.
- Sobra no mover pilar (perfil): recorte das nervuradas (~0,6 s) e `_lados`/`_aneis_da_malha` da laje de 1.300 furos.
