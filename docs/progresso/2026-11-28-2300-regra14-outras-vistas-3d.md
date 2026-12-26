## 28/11/2026 — Regra 14 nas outras janelas 3D (ferros em 3D, bloco isolado, cortina)

Pedido (28/11/2026, para não parar): levar a regra 14 (estilo do Trimble Connect em TODA vista 3D) às outras vistas
3D, como o 3D de armaduras dos detalhes. Levantamento: ferros em 3D (pilares, vigas, sapatas, blocos, a partir do
editor), bloco isolado (bielas e tirantes), análise da cortina, superfície N-Mx-My e campo de tensões do bloco
flexível. As duas últimas são gráficos de resultado (cores do resultado), ficaram como estavam.

O que mudou:
- Ferros em 3D: com o concreto translúcido, o desenho fora da tela saía com o fundo PRETO e sem o concreto (o FXAA da
  luz realista). Sem o FXAA (o MSAA da janela já suaviza), o fundo é o #EEEEEE do Trimble (toda `Vista3D` no claro,
  não só a janela do modelo) e o concreto tem o material medido no Trimble; o aço continua com o brilho (23/11).
- Bloco isolado: fundo #EEEEEE chapado no lugar do degradê, a luz única do Trimble e o concreto (bloco, pilares,
  estacas) no cinza e no material do Trimble. A análise da cortina, no claro, com o mesmo fundo.
- `renderer_vtk`: `fundo_trimble`, `luz_trimble` e `material_concreto_trimble` para as janelas que não usam o
  `RendererVTK`.
- Teste: `tests/test_vistas3d_regra14.py` (fundo 238/255, material 0,529/0,484/0, luz (−0,056; 0,067; 0,996), sem FXAA,
  aço com brilho).
- Miniatura do 3D nos «Itens da pasta» com o mesmo fundo do Início (#EEEEEE).
- Capturas: `docs/capturas/VIS-regra14-*.png` (antes e depois; a miniatura).

Pendências: ok visual (RV na página de revisão).
