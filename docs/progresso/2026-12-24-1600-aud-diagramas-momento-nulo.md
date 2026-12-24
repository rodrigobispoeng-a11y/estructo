## 24/12/2026 — AUD: diagramas da laje com momento nulo numa estação

Achado na leitura a fundo das lajes (pedido do Eng. Rodrigo de 24/12).

- No editor de lajes, com o momento exatamente nulo numa estação (ponta livre, rótula), a linha do diagrama voltava para antes da estação
  (até para fora da laje) e o valor do trecho seguinte não era escrito. Agora a cor troca na própria estação e cada trecho tem o seu valor.
- Só o desenho dos diagramas no editor: nenhum cálculo, armadura ou planta muda.

**Testes:** `tests/test_editor_laje_visualizar.py` (oráculos à mão) e os 67 testes do editor de lajes.
