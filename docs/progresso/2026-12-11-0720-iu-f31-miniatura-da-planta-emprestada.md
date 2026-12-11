## 11/12/2026 — IU.F31: miniatura da planta com as figuras da planta aberta

- Perfil do trocar de pavimento no OBRA-7: depois da troca, a miniatura da planta do Início (`imagem_planta`) criava
  uma `VistaPlanta` fora da tela e refazia `figuras_da_planta` do mesmo pavimento que a tela acabara de desenhar.
- `imagem_planta(..., plantas_abertas=)`: a planta aberta do mesmo edifício e pavimento, fora da plotagem e com a
  mesma configuração das figuras (vizinhos, escala, locação conjunta, fôrma sem locação), empresta `figuras`;
  `JanelaPrincipal._plantas_abertas()` lista as plantas dos editores.
- OBRA-7 (xvfb): trocar para o maior 1,40 → 1,03 s.
- Teste: `tests/test_miniaturas_modelo.py::test_planta_empresta_as_figuras_da_planta_aberta_e_sai_igual`.
