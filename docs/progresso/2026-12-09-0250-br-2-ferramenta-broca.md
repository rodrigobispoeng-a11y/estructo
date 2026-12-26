## 09/12/2026 — BR.2 ferramenta «Estaca broca» no modelador

- Comando de domínio `comandos_modelador.inserir_broca(edificio, pavimento_id, ponto, diametro, profundidade, nome)`
  (nome estável para o MCP, Ctrl+Z desfaz), que usa `fundacoes.estacas.broca.nova`: broca sob a viga baldrame do clique,
  centrada no eixo, nasce na planta de baixo, profundidade guardada no `rebaixo_base` (D-1403).
- Aba Fundações › Criar: botão «Estaca broca» com ícone próprio (viga sobre a broca no solo), dica no botão, comando de
  clique `broca` e janela `JanelaEstacaBroca` (diâmetro em cm e profundidade em m, lembra o último pedido).
- Propriedades do pilar › Detalhamento: «Estaca broca» Sim/Não.
- Testes: `test_estaca_broca.py` (lançamento com oráculo à mão do rebaixo e do comprimento; recusas) e
  `test_interface_funcoes_pilares.py::test_estaca_broca_pelo_clique_sobre_a_viga` (botão, clique, desfazer).
- Pendências: BR.3 (carga pela reação), BR.4 (DFS de volta ao TQS), D-1403 (prefixo próprio?).
