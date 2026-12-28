## 26/12/2026 — REV (janela principal): a seleção que a IA muda e o resultado guardado de antes

Revisão linha a linha do código (pedido do Eng. Rodrigo de 26/12/2026). `estructo_ui/janela_principal.py` foi lido inteiro.

**Erros corrigidos**
- Depois de um comando da IA, a planta e o 3D mostravam selecionado o elemento novo, mas o Delete, o Mover e as propriedades agiam no que
  estava selecionado antes. A seleção agora é uma só, na tela, na árvore e nos comandos.
- As tabelas de resultados (vigas, pilares, sapatas, blocos e radiers), os diagramas da viga e a calculadora V-PRO da viga do modelo abriam
  o processamento guardado sem dizer que o modelo tinha mudado depois dele. A barra de estado e a lista do processamento avisam; os valores
  não mudam. Usa o `processamento_desatualizado` do #2737.
- A piscina escolhida na árvore fica realçada na planta e no 3D.

**Testes**: `tests/test_selecao_e_resultado_antigo_26_12.py` (3); falham no código anterior.
