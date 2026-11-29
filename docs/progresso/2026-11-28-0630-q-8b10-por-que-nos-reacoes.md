## 28/11/2026 — Q.8b10 «Por quê?» dos nós e das reações

**O que mudou**
- `blocos/por_que.py`: `explicar_no` (classe pela 22.3.2 com as barras de aço tracionadas ancoradas no nó, limite
  fcd1/fcd2/fcd3 = k·αv2·fcd com αv2 e fcd, tensão governante = a maior entre as bielas que chegam, σ = V/(A·sen²θ), e
  a pressão de contato |Fz|/A, taxa e situação, equilíbrio do nó) e `explicar_reacao` (método, parcelas do R1, força
  transversal e momento na cabeça quando há, equilíbrio vertical conferido fora do método: ações verticais = soma das
  componentes verticais das reações axiais, e a parcela não absorvida).
- Visualizador: o botão «Por quê?» explica a linha escolhida da aba à vista (Reações, Nós e ancoragem, Bielas e
  tirantes); duplo clique nas três tabelas.
- Testes: `tests/test_blocos_por_que.py` (+2: nó da estaca CCT com limite 11,57 MPa à mão; reação de 700 kN por
  estaca e soma vertical = 1400 kN à mão) e `tests/test_blocos_por_que_tela.py` (+1).
- Captura: docs/capturas/Q.8b10-por-que-nos-reacoes.png.

**Pendências**
- O deslocamento do bloco rígido (R2) não entrou na explicação da reação: o vetor guardado em `ResultadoReacoes`
  depende da rigidez adotada para as molas e precisa de revisão antes de ir para a tela.
- Restante do Q.8b: verificações e campos de tensão no visual do All-Block.
