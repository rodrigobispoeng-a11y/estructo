## 28/11/2026 — U.15r1 Figura da seção do pilar no memorial (M.8b)

O que mudou:
- `estructo/memoria.py`: bloco `Figura` (polígonos, círculos, linhas e textos em metros; legenda; lado maior em mm),
  com ida e volta por `para_dict`/`de_dict`.
- `pilares/memoria_pilar.py`: os dados do lance levam a seção transversal desenhada a partir da seção dimensionada
  (`res.escolha.secao`): contorno, furos, barras do arranjo adotado, eixo do estribo na retangular e as cotas em cm.
  Nenhum número novo.
- `desenho/memorial_pdf.py`: a figura em escala, monocromática, com legenda em itálico. No Intermediário, depois da
  tabela dos dados dos lances, cada desenho diferente sai uma vez, com os lances que o têm.
- `tests/test_memorial_m8_figuras.py` (2): contorno 0,20 × 0,50 m e barra de canto a c + φt + φ/2 = 0,040 m das
  faces (x = ±0,06 m, y = ±0,21 m), conferido à mão; a figura no PDF nos dois níveis.

Pendências: U.15r2 diagramas da viga; U.15r3 anexo com a auditoria.
