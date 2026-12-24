## 24/12/2026 — CAL.19a: blocos desalinhados tiravam a grelha do pórtico (D-2706, V130 da OBRA-2)

- Sintoma: o detalhe da V130 (14/35, 13,8 m) da OBRA-2 não saía, «impossível dimensionar».
- Causa: milésimos de milímetro de diferença entre as fileiras de blocos de uma laje treliçada viravam nervuras de travamento, com barras de
  mesmo id. O nó ficava sem equilíbrio e as cargas das lajes da Cobertura inteira não iam da grelha ao pórtico. A V130, que se apoia nas
  lajes, virava um balanço de 13,8 m.
- Mudou: faces de bloco a menos da precisão dos nós (2 mm) são a mesma face; barras repetidas entre os mesmos nós têm ids próprios.
- Medido na OBRA-2 (Md, kN·m, o maior em módulo):

| Viga da Cobertura | Antes | Agora |
|---|---|---|
| V130 | 1 268,9 | 28,6 |
| V101 | 578,3 | 12,0 |
| V128 | 739,3 | 63,8 |
| V129 | 373,3 | 0,6 |

- A V130 no TQS tem cerca de 21 kN·m característicos (29 de cálculo) e 2 ø 10 em cima e embaixo; aqui sai com 2 ø 8 corridas e reforço no apoio.
- Os esforços dos pilares e das fundações da OBRA-2 também mudam: antes não recebiam as lajes da Cobertura.
- Testes: `tests/test_travamento_degrau_micrometrico_d2706.py` (nervuras à mão, ids sem repetição, equilíbrio dos nós de laje).
- Pendente: a V142 da OBRA-2 segue sem detalhe («A viga não tem apoio.»), como antes.
