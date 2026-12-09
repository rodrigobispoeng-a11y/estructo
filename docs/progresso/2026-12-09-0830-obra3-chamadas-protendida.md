## 09/12/2026 — OBRA-3 R02 folha 012: títulos de pilares com chamada e hachura da viga protendida

- Títulos de pilares próximos (P104 sobre P2, P107 sobre P7) saíam um sobre o outro; a entrega afasta e liga com linha
  de chamada. `planta.afastar_titulos_de_pilares` (só na plotagem): de cima para baixo e da esquerda para a direita, o
  título que encosta noutro título ou noutro pilar vai ao primeiro lugar livre (direita, baixo, cima, esquerda; 8, 12
  e 16 mm de papel) e fica como movido (linha de chamada do PLA-37). Título movido pelo grip não muda.
- Viga protendida (D-1337, hipótese pela descrição do Eng. Rodrigo; padrão não achado nas entregas): partes
  «protendida» (sólida amarela) e «protendida_listras» (diagonal laranja) com 60 % no esquema; item «Vigas protendidas
  hachuradas» nos parâmetros de visualização; cores e transparência do PDF nos critérios de pranchas; no DXF a hachura
  sólida vai atrás das de linhas. Conferido numa cópia da OBRA-3 com VP101/VP102 marcadas como protendidas (a obra não
  tem protendidas).
- Testes: tests/test_titulos_pilares_09_12.py, tests/test_viga_protendida_planta_09_12.py,
  test_planta_dxf::test_hachura_solida_atras_das_listras.
