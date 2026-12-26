## 25/12/2026 — IU.TM3: alças nas pontas, capturas e comprimento digitado no desenho

- Terceira e última fatia das ferramentas de modelagem como as do Tekla.
- Com uma viga ou uma barra escolhida, o comprimento aparece junto dela. O clique abre o campo, Enter aplica, e o botão das setas troca a ponta que
  anda, marcada no desenho. Na planta, a cota se desliga em Exibir › Cota da viga escolhida.
- Nas vistas de trabalho e em nós e barras, a peça escolhida ganha uma alça em cada ponta: arrastar, ou clicar na alça e depois no destino, ou digitar a
  coordenada. Só a peça escolhida muda; para levar todas as do nó há o Mover nó. A barra de macro não tem alças.
- Capturas novas: pé da perpendicular, interseção de barras no 3D e direção da própria peça, com o comprimento em centímetros inteiros.
- Na planta, esticar ou encurtar a viga pelo grip da ponta inicial, na mesma reta, deixou de tirar furos e cargas do lugar.
- Desempenho: a estrutura em 3D fica guardada numa imagem enquanto só o cursor anda. No galpão de 265 barras, na nuvem, cada movimento caiu de 118 para
  10 ms, também ao lançar perfis.
- Teste: `tests/test_edicao_direta_iu_tm3.py`; capturas e tempo por `tools/bench/capturar_tm3.py`.
