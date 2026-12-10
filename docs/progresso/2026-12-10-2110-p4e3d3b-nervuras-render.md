## 10/12/2026 — P.4e3d3b: nervuras das barras também no render (ray tracing)

Continuação do P.4e3d3 (aprovado pelo Eng. Rodrigo em 10/12/2026).

- `renderizar.malhas_das_nervuras`: escolhe os trechos com a câmera e a resolução do render (com a superamostragem),
  orçamento de 3 milhões de triângulos, material do aço da barra e a aresta dos ferros; barra translúcida ou fora dos
  sólidos mostrados fica lisa; com o corte da vista, recortadas sem tampa (a tampa é a do tubo liso).
- `DialogoRenderizar(nervuras=…)`, passado pela janela 3D única (`renderer.nervuras`).
- Teste em `tests/test_nervuras_barras.py`; captura `docs/capturas/P.4e3d3b-nervuras-render.png` (CPU, sem remover ruído).
- Pendência: nervuras no viewer web (próxima fatia).
