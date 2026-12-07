## 07/12/2026 — P.12d6c Chamadas do pilar em L e U afastadas entre si e das linhas

- Item: P.12d6c (pendência do P.12d6b: no pilar em L/U o desenho dos pilares sobrepunha chamadas, «C=153C/12», e o
  croqui do 2º estribo caía em cima da cota do pé-direito, das barras e da faixa; regra do Eng. Rodrigo de 22/11/2026,
  textos afastados das linhas de ferro e de cota). Vale para a calculadora e para os pilares do modelo
  (`estructo/aplicacoes/pilar_desenho.py`).
- O que mudou:
  - os outros estribos da camada (um por retângulo da L/U) ficam lado a lado pela caixa do croqui COM a chamada dos
    dois (a chamada do novo, centrada embaixo dele, passava da perna esquerda e encostava na do anterior);
  - `_Pilar.afastar_elevacao`: a elevação inteira (níveis, cota do pé-direito, barras, faixa dos estribos e textos dela)
    vai para a direita até ficar a 3 mm de papel da coluna da seção e dos croquis, só onde as duas se encontram na
    altura; o retangular estreito não muda (deslocamento 0);
  - o texto «n c/s no traspasse» que cruzava a linha do nível (traspasse encostado no nível) escorrega para o lado do
    traspasse até 1 mm da linha; o centrado no meio continua quando não cruza (teste antigo intacto);
  - «1:50» em pé começando 1,5 mm acima do nível da base (antes cruzava a linha), como o «1:35» do P5 do DXF modelo
    DET-PILARES, e à direita dos textos da faixa no pé do pilar;
  - estribo circular: a chamada embaixo do croqui, em duas linhas, como no retangular (saía inclinada por cima dele).
- Testes: `tests/test_pilar_l_u_chamadas.py` (oráculo geométrico: retângulo de cada texto × outros textos e × cada
  segmento desenhado; falha no código antigo em L e U da calculadora e do modelo e no circular). Arquivos de pilares,
  colisão e do detalhe das calculadoras (116) verdes.
- Capturas antes/depois em /mnt/project-files/estructo/pilares-l-u-chamadas/.
- Pendência (fora do item): no retangular de 3 lances do teste (P39), a chamada «4 N4 ø 10 C=270» do último lance
  cruza a linha do nível COB2 (barra com prolongamento acima do topo); a chamada em pé é posta pelo
  `ferro_desenho.representacao` no meio do trecho, sem olhar os níveis.
