## 11/12/2026 — IU.F39: malha de tela da vista 3D pelo Delaunay do GEOS (I1b)

Item I1b da segunda rodada do diagnóstico de desempenho.

- `triangulacao.triangular_tela`: polígono com furo (ou com 32 vértices ou mais) sai pela triangulação de Delaunay
  com restrições do GEOS (`shapely.constrained_delaunay_triangles`, sem pontos novos), no mesmo contrato de
  `triangular_aneis`. Conferência: todo vértice é dos anéis e a soma das áreas dá a da região; senão (ou cubeta
  encostada que nem o `make_valid` resolve) sai o corte de orelhas, como antes. Usada só por `malha3d._peca` (vista
  3D e viewer); o recorte 3D, que dá volumes, continua no corte de orelhas.
- `malha3d._peca` guardava 20 mil peças e a OBRA-7 tem 25,7 mil na vista: percorrida em ordem, a memória perdia todas
  e cada comando refazia as malhas do edifício inteiro. Agora guarda até 131 mil.
- Tela: muda só a diagonal interna das tampas (a tela desenha as arestas dos anéis). Perspectiva Esquemático 1600×1200
  da OBRA-7: 1 pixel de 1,92 milhão diferente (rasterização na diagonal); OBRA-2 igual.
- OBRA-7 (nuvem): malhas ao abrir 10,6 → 3,4 s; malha depois de mover pilar 6,7 → 1,7 s.
- Teste: `tests/test_triangulacao_tela_i1b.py` (área da região pelo laço de Gauss, contrato dos índices, cubeta
  encostada, polígono pequeno igual ao corte de orelhas).
