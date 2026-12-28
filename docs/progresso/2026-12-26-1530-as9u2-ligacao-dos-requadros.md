## 26/12/2026 — AS.9u2: ligação do contorno dos vãos

- Cobertura: as pontas dos barrotes, das travessas e das terças cortadas saem com a ligação calculada no processamento, uma cantoneira parafusada na alma das duas peças, com os esforços do
  pórtico e a sucção local do vento (D-4040). O relatório «Perfis de aço» traz o tamanho, a quantidade e a verificação que governa; a que não atende ou não se calcula vai à Central.
- Piso: o painel do vão, a prancha da laje e a paginação dos painéis dizem em que «Ligações do projeto» está a ligação do requadro, ou de que barras ela falta. Antes diziam que não era dimensionada.
- Corrige a prancha de telhamento, que parava com erro no ramo do #2659 por uma função repetida em `metalica_vistas.py`.

Testes: `tests/test_ligacao_requadro_as9u.py`, com cada verificação conferida à mão.

Obras já processadas: processe de novo as «Estruturas metálicas» nos edifícios com abertura na cobertura.

Pendências: a cantoneira no 3D e nas pranchas (AS.9u3); a carga de parede ou guarda-corpo na borda do vão continua digitada à mão.
