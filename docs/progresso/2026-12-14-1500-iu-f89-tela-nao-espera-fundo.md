## 14/12/2026 — IU.F89: a tela não espera as linhas de fundo

Pedido do Eng. Rodrigo (14/12/2026 13h08 UTC): «no modelador, por exemplo, abrir os parâmetros de visualização travam
a tela por alguns segundos». Frente «Cortar os tempos do modelador».

Medida (OBRA-7, maior pavimento, janela real em xvfb na nuvem, main b70d2a4, clique → janela pintada e OK → planta
pintada, prioridade da tela ligada como no `app.py`, sem perfilador):

| Momento | Medida | main | IU.F89 |
|---|---|---|---|
| até ~90 s depois de abrir (folhas e 3D sendo preparados) | 1º clique, abrir a janela | 6.333–7.867 ms | 266 ms |
| | abrir a janela, P50 | 313 ms | 70–82 ms |
| | OK sem mudar, P50 (máx.) | 1.391 (8.916) ms | não redesenha |
| | OK mudando um item, P50 (máx.) | 4.045 (5.113) ms | 1.025–1.319 (2.330) ms |
| preparo das folhas terminado | abrir / OK sem mudar / OK mudando | 23 / 121 / 800 ms | 23 / 0 / 800 ms |

Causa: a preparação das folhas (EM.9), as malhas e o recorte do 3D rodam noutras linhas e cedem a vez à tela
(`estructo.prioridade.ceder`, M11) só quando a tela está marcada ocupada pelos avisos do despachante do Qt. Três furos:
1. no despachante do glib (Linux) o `awake` chega depois de tratar os eventos: a tela ficava «parada» enquanto
   trabalhava;
2. em qualquer sistema, C++ que volta ao Python item a item com o laço «parado» (apagar a cena de uma vista velha: cada
   item pede o interpretador para se desligar; py-spy mostrou o 1º clique preso em `QGraphicsScene::clear` →
   `Shiboken::Object::destroy` → `GilState`) não marca nada, e a tela esperava a vez do interpretador a cada item;
3. dentro de um bloco do DXF (a planta de fôrmas é quase toda bloco) e no recorte do 3D não havia ponto de ceder.

O que mudou:
- `prioridade`: batida da tela (`prioridade_tela` liga um temporizador preciso de 8 ms que chama `bater`); sem batida
  há mais de 25 ms a tela está ocupada. A espera da linha de fundo olha a cada 2, 4, 8, 16 ms (cada volta pede o
  interpretador e tirava a vez da tela).
- `desenho_vista`: o fundo do ezdxf cede a cada 8 itens (também dentro dos blocos); `recorte_malha.subtrair` cede no
  meio dos triângulos, das faces e das arestas.
- `editar_parametros_planta`: OK sem mudança não redesenha a planta.

Resultado igual: o molde feito na linha de fundo cedendo dentro dos blocos é o mesmo desenho, item a item, do oráculo
do EM.9; a malha do recorte é a mesma da linha da tela. Testes: `tests/test_tela_cede_iu_f89.py`.

Limite da medida: na nuvem (glib). No Windows o `awake` vem antes dos eventos, então o furo 1 pesa menos lá; os
furos 2 e 3 valem nos dois. Roteiros em `privado/DESEMPENHO/pt1/`.

Pendências (próximas fatias da frente): OK mudando um item refaz a planta inteira (0,8 s mesmo com as linhas de
fundo paradas: `cena.clear` e as 1.900 figuras do pavimento); remedir os demais comandos do modelador na main de hoje.
