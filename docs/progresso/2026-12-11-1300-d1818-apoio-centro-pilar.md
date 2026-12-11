# 11/12/2026 — D-1818: viga que muda de seção dentro do pilar apoia no centro dele

- **Item:** P104 da OBRA-9 × TQS (deriva sob verticais, 5ª fatia).
- **O que mudou:** `portico.estacoes_nos_pilares` troca o vértice alinhado do eixo dentro do pilar pela projeção do
  centro (`_vertices_alinhados_no_centro`), critério `portico_apoio_no_centro_do_pilar` (padrão 1).
- **Por quê:** no .POR do TQS V22 a V207 tem o nó no centro do P104 (P1 explícita 418); aqui a estação ficava no
  vértice da mudança de seção, 8 cm fora. P104 ΣM 10,1 → 13,2 (TQS 13,2); erro |M| da OBRA-9 6/8 → 5/7 %; OBRA-10 igual.
- **Teste:** `tests/test_portico_apoio_centro_pilar_d1818.py` (pontas físicas à mão, regra nova e antiga).
- **Pendências:** confirmar no TQS V26 (Modelos IV e VI).
