## 29/11/2026 — Prévia da planta do pavimento como a do modelador

Pedido do Eng. Rodrigo (29/11/2026, 10h03 Cuiabá): «a prévia da planta do pavimento na janela principal deve aparecer
como prévia do modelador e não como imagem estática».

O que mudou:
- `VistaPrincipal.definir_planta` (estructo_ui/navegador.py): o pavimento escolhido na árvore mostra a `VistaPlanta`
  do modelador, enquadrada, no lugar da imagem guardada (que só existia depois de abrir o pavimento uma vez).
- Só olha (`_FiltroPreviaPlanta`): roda e botão do meio fazem o zoom e o arrasto do modelador, o botão esquerdo também
  arrasta, dois cliques abrem o modelador, dois cliques com o meio enquadram; sem seleção, menu ou teclas de comando.
- Aproximar, Afastar e Enquadrar da barra da vista passam a valer na planta. A planta acompanha as alterações do modelo
  (`aplicar_diferenca`, `recarregar_modelo`) e o fundo escuro.

Teste: `tests/test_previa_planta_viva.py`.
