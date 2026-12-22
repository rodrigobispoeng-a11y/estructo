## 11/12/2026 — EM.3: plantas e cortes refeitos ao emitir numa ação só

- `refazer_plantas_das_folhas` executava uma ação por desenho trocado (notas, planta com a tabela de consumo, corte):
  cada uma validava o projeto e redesenhava as folhas abertas (2 × 20 s no perfil da planta de fôrmas da OBRA-7).
  Agora as trocas vão numa diferença só («Refazer plantas e cortes das folhas»; um Ctrl+Z volta todas); com uma troca
  só, a diferença dela, como antes. `planta_folha.mesmo_desenho` lê o desenho guardado uma vez (eram duas).
- Medida (OBRA-7, sem perfil, com EM.1 e EM.2): emitir a planta de fôrmas 61,96 → 33,39 s, a de locação 46,55 →
  22,77 s; os 6 DXF emitidos e os desenhos guardados das folhas (assinatura de `planta_folha`) iguais à main.
- Teste: `tests/test_emitir_plantas_uma_acao_e3.py` (oráculo: `trocar_dxf` de cada desenho sozinho).
- Pendência: o resto do tempo da planta é a exportação (`quantitativos_planta._recortados` com os encontros 3D) e o
  desenho dos blocos na folha (EM.5, EM.6).
