# 2026-11-23 00:20 — Furo inserido no editor de armaduras da viga

Pedido do Eng. Rodrigo (22/11/2026): inserir e calcular furos livremente no editor de armaduras da viga, mesmo sem o
furo na planta; ao inserir, perguntar se o furo também entra na planta do modelador.

- Ribbon do editor: grupo «Viga» com «Inserir furo» (só no detalhe `armadura_viga`); o furo se desenha como retângulo
  (dois cantos, com snaps).
- `viga_desenho.furo_do_retangulo`: retângulo da elevação → `FuroViga` (centro ao longo do eixo, largura, altura,
  referência Topo); recusa furo fora da altura da viga.
- `FuroViga.em_planta`: o furo entra sempre no cálculo; a planta do modelador só o mostra quando a resposta foi sim.
- `JanelaPrincipal.aplicar_furo_da_viga`: comando `criar` (com desfazer) e detalhe refeito pelo cálculo; o editor reabre.
- Testes: `tests/test_furo_no_editor_viga.py` (oráculo à mão: 2,00–2,20 × topo−0,35…topo−0,15 → F1 em 2,10 m, 20×20, H15).
- Capturas: `docs/capturas/ARM-furo-1-desenho.png`, `ARM-furo-2-refeito.png`.

Pendência: a conferência acusa marcas diferentes para o mesmo estribo dos dois lados do furo (N5/N10, N8/N9) no detalhe
refeito; é do detalhamento de furos já existente, a tratar com a renumeração automática.
