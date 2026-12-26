## 19/12/2026 — JA.8f: calculadoras sem esperar o scipy.optimize na 1ª abertura

Perfil da 1ª abertura da calculadora de pilar com a obra aberta (OBRA-7, nuvem): 0,57 s dos 0,83 s eram o import do
`scipy.optimize` pedido pelo ELU da seção (`concreto/secao/elu.py`); o bloco pede o mesmo nas bielas.

- `estructo_ui/pre_carga.py`: `scipy.optimize` entra nos módulos da pré-carga da partida (linha à parte, depois do
  `scipy.linalg`).
- `tools/bench/medir_aberturas.py` e `perfil_comando_janela.py` iniciam a pré-carga como o `app.py` (sem ela, a 1ª
  abertura de cada calculadora media imports que no programa já estão feitos).

Medidas (OBRA-7, nuvem, xvfb, 1ª abertura, os dois com a pré-carga): calculadora de pilar 328 → 246 ms, viga
protendida 376 → 130 ms; as demais iguais. Ainda acima de 0,3 s: bloco (~0,4 s), muro, alavanca e estaca, a cada
abertura, quase tudo na criação da janela do VTK (OpenGL por software na nuvem; medir no notebook).
Seção oblíqua com a obra aberta: cai na nuvem dentro de uma linha do llvmpipe (Mesa; `gdb` sem quadro do Estructo);
sozinha abre em ~0,12 s. Achado: os botões «+ barra»/«− barra» nunca somem (`setRowVisible` com os botões, que estão
numa linha de layout; o Qt avisa «Invalid widget»): correção à parte, por mudar a tela.
Testes: `tests/test_pre_carga_iuf11.py` (5 passaram).
