## 11/12/2026 — IU.F28: editar anotação sem refazer a planta

Pedido do Eng. Rodrigo (11/12/2026): «demora na inserção de títulos nas plantas de fôrmas»; prioridade de fluidez.

- `VistaPlanta.aplicar`: diferença só de anotações (`DesenhoPlanta`, `GrupoTitulosPlanta`) vai para
  `_redesenhar_so_desenhos`: tira os itens dos desenhos e dos furos de viga (as chaves que `_desenhar_desenhos` e
  `_desenhar_furos_viga` criaram; cargas, volumetria e eixos também moram em `itens_desenho` e ficam), desenha de novo
  e empilha antes da marca invisível que `_redesenhar_cena` põe depois deles (a ordem entre itens de mesmo Z fica a da
  planta inteira). Fora do caminho curto: cortes na planta, folha arranjada e isolamento.
- `planta.uniao_das_faces` + `vazio_nas_faces(..., uniao=)`: a união das faces calculada uma vez por planta.
- `planta.ponto_do_titulo_da_laje` guardado pelos bits do contorno (`float.hex`), até 20 mil.
- Lição: no PySide, guardar num conjunto os invólucros de `cena.items()` apagava, ao sair da função, itens da planta
  criados em Python sem referência guardada (eixos das vigas, vizinhos). Listar os itens novos pelos dicionários.
- Medição (OBRA-7, xvfb): redesenhar 1,00 → 0,59 s; desfazer título 2,76 → 1,88 s; mover viga 7,60 → 6,08 s;
  trocar para o maior 2,06 → 1,56 s. O título automático (11,6 → 10,6 s) ainda é quase todo conferência do projeto
  (thread «Tornar os comandos do editor instantâneos», PR #1339).
- Testes: `tests/test_planta_so_desenhos_iuf28.py` (cena do caminho curto = planta inteira, título automático,
  desfazer, mover texto com seleção; união única; memória do título da laje).
