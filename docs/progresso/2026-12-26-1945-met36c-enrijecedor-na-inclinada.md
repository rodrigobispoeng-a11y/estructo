## 26/12/2026 — MET.36c: enrijecedor na viga inclinada e na medida certa

- O cursor da macro «Enrijecedores» prende também nas mesas da viga inclinada que chega, de perfil constante ou de altura variável, e na alma da que chega torta em planta.
  A altura é a da mesa na face do pilar, ou na chapa de topo, igual à dos enrijecedores que a macro do joelho cria (D-3844).
- A mesa do pilar que chega a uma viga deixa de se chamar «de cima» e «de baixo».
- O enrijecedor ganhou no desenho as cotas do começo e do fim da peça; clicar em qualquer uma e digitar muda a posição. Nos repetidos, há também a cota do espaçamento, e a
  posição é a do primeiro, inclusive no automático. A emenda numa peça só ganhou as mesmas cotas.
- A cota maior que a janela mostra o valor no meio do trecho visível.
- Corrigido: a cota de 1.000 mm ou mais abria com o ponto de milhar, e Enter sem mudar nada a lia como 1,5 mm. O campo abre sem o ponto, e «1.500» digitado pede para escrever sem ele.
- Limite: a peça de altura variável ainda não recebe enrijecedor avulso (D-3696).

Testes: `tests/test_enrijecedor_na_inclinada_met36c.py`. Capturas e GIF: `tools/bench/capturar_met36c.py`.

AGUARDA VALIDAÇÃO: ok visual das cotas de posição e do cursor na viga inclinada.
