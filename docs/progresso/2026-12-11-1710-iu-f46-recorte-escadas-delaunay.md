## 11/12/2026 — IU.F46: recorte 3D das escadas com a planta da laje pelo Delaunay do GEOS

Sobra do IU.F38 (fila de fluidez, item b). Não é bit a bit: APROVADO pelo Eng. Rodrigo no cartão de 11/12/2026 17h00 UTC («Trocar pelo Delaunay do GEOS»).

- `recorte_malha._pecas_do_prisma` triangulava pelo corte de orelhas (Python) as lajes com cubetas que as escadas
  alcançam: 7,2 s ao abrir o 3D da OBRA-7 (41 cortadores, 19 lajes distintas). Agora usa `triangular_tela` (Delaunay
  conferido do GEOS, IU.F39), guardada pelos bits dos anéis como `triangular`, e monta os planos das peças em vetor.
- OBRA-7: `Cena3D.carregar` 14,5 → 8,8 s (peças 7,2 → 1,9 s). Das 25.680 peças da cena, mudam 4 escadas: mesmas
  arestas vivas, mesma área, mesmos vértices; mudam as diagonais internas das faces cortadas e o volume em até
  3e-16 m³. Vista 3D: edifício 0 pixel diferente; vistas das escadas no máximo 71 pixels com 1 nível de cinza.
  10 outras obras (OBRA-1, OBRA-2, OBRA-3, o edifício-modelo e mais 6): nenhuma peça muda.
- Testes: `tests/test_recorte_3d_escadas_delaunay_iuf46.py` (peças cobrem a planta, oráculo à mão 9,6336 m²;
  triangulação guardada); `test_recorte_3d_escadas_fluidez_b` passa a vigiar `triangular_tela`.
- Capturas lado a lado: /mnt/project-files/estructo/fluidez-escada-3d/ (fora do repo: obra privada).
