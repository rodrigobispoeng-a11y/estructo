## 08/12/2026 — Lajes das obras reais: erro por pavimento e contorno com ruído de 0,1 mm

- Item: diagnóstico «por que as treliçadas não são dimensionadas nas obras reais» (continuação do PR das justapostas).
- O que mudou:
  - `lajes.painel`: vértice a até 1 mm da reta das vizinhas é colinear e coordenadas a até 1 mm são a mesma
    (`TOL_CONTORNO`). Sete treliçadas retangulares da OBRA-2 02-COBERTURA eram recusadas como «não retangulares» por
    um lado com 21,1167 e 21,1168 m (ruído da importação).
  - `ferro_desenho.faixa_de`: ferro de uma barra com faixa comprida desenha o ponto da barra (BOTANIQUE
    12-RESERVATÓRIO: «faixa com comprimento precisa de 2 barras ou mais» derrubava as plantas de lajes da obra).
  - `laje_desenho.documentos`: o erro de desenho de um pavimento vira aviso dele (`_documentos_do_pavimento`), como
    vigas (#1111) e pilares.
- Medido: OBRA-2 treliçadas dimensionadas 7 → 13 de 17; BOTANIQUE 12-RESERVATÓRIO volta a sair.
- Testes: `tests/test_lajes_erro_por_pavimento.py`.
