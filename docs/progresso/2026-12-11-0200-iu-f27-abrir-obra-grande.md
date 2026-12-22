## 11/12/2026 — IU.F27: abrir obra grande (3D das lajes com cubetas)

Pedido do Eng. Rodrigo (11/12/2026): «estou sentindo bastante lentidão ao manipular arquivos maiores». Medido na nuvem
com o OBRA-7 (74 MB, 25.578 prismas, lajes com até 1.644 cubetas): o recorte dos encontros e as malhas do 3D, que a
abertura do projeto faz numa linha de cálculo (IU.F24), levavam 1.066 s na main (348c8ee). O registro da vigia do
notebook (06–11/12) mostrou a mesma conta (35 s numa importação do TQS) e o mesmo recorte em cada mover/desfazer.

- `geometria/triangulacao.py`: as pontes até os furos com as distâncias, os cruzamentos e o «vértice no meio» em
  vetor (mesmas operações de ponto flutuante; sem `**`, que no Python usa o `pow` da biblioteca C e difere de x·x no
  último bit em ~0,1 % dos casos: perto do par escolhido a ordem é refeita pela conta exata); os pares ordenados em
  lotes (`_em_ordem`, mesma ordem do argsort estável). Corte de orelhas: canto de cada nó guardado (vizinhos e o nó
  que está dentro), a volta seguinte começa na menor posição que o corte pode ter mudado, «algum nó dentro» em vetor
  só nos nós da grade perto da caixa do triângulo (`_folga_do_triangulo`: pelas coordenadas baricêntricas, todo ponto
  aceito com a tolerância fica na caixa com folga 2·EPS/2A·largura). Polígonos com 200 vértices ou mais guardados pelos
  bits dos anéis (a malha da vista e o cortador do recorte pedem a mesma laje). Laje de 914 cubetas: 14,3 → 0,6 s.
- `geometria/recorte_malha.py`: cortador do prisma guardado pelos bits do contorno, furos e cotas (cada lance de
  escada pedia o da mesma laje); `_pecas_perto`: só as peças cuja caixa exata com TOL (triângulo afastado de TOL,
  cantos pelas interseções das retas) toca a caixa do triângulo; a peça longe daria pedaço vazio.
- `geometria/encontros.py` (`marcar_emendas`): lados de cada vizinho uma vez, com as caixas em vetor; o «lado sobre um
  lado» vem antes do ponto dentro do vizinho (que percorre todos os furos). Mesmas duas condições.
- Resultado no OBRA-7: recorte + malhas 1.066 s → 33 s; hash de todos os prismas recortados (emendas ordenadas) e de
  todas as malhas igual ao da main (5339663a720079d9 nos dois).
- Testes: `test_abrir_obra_grande_iuf27.py` (11): oráculo = o algoritmo de antes escrito no teste (Eberly 2002–2015),
  igualdade exata em 600 polígonos sorteados (grade de 1 mm a 0,5 m, colineares, empates), lajes com 110 cubetas a 0°,
  17° e 90°, ordem em lotes × argsort com empates e NaN, folga do triângulo em triângulos finos, recorte pelas peças
  perto × todas, cortador guardado (0,0 × −0,0), emendas × as de antes. Fora do repositório: 8.000 polígonos sorteados
  e as lajes do OBRA-7 (até 1.403 furos) iguais à main.
- Pendências (fila no HANDOFF «Interface fluida»): títulos e anotações em Fôrmas, trocar pavimento, cópia de
  recuperação e estado do projeto por comando, IFC/TQS em segundo plano.
