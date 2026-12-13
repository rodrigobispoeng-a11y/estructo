## 13/12/2026 — IU.F83 Arestas livres das lajes guardadas e Esc sem tirar o painel da rolagem

3º ranking de desempenho, A.3 (comando antes da pintura) e A.7 (Esc), na OBRA-7.

O que mudou:
- `planta.arestas_livres_das_lajes(lajes, apoios)`: as caixas dos contornos dos apoios saem uma vez para todas as lajes
  (antes, cada laje refazia as de todos os apoios) e as arestas livres de cada laje ficam guardadas (`MemoPeloValor`,
  lugar = laje) pelos anéis dela e pelos anéis dos apoios que tocam a caixa dela, na ordem. A conta é a de sempre
  (`arestas_livres_da_laje` continua igual para quem a chama). `VistaPlanta` usa a nova.
- `Inspector`: a rolagem fica sempre com o mesmo palco (QWidget com QVBoxLayout sem margens), e o conteúdo da vez
  (painel do objeto, painel externo da folha ou o vazio) é o único widget do layout. Trocar o conteúdo tira o anterior
  do layout e o oculta, sem trocar de pai; o widget pinta o próprio fundo como no `setWidget` da QScrollArea.
  `conteudo_da_rolagem()` substitui `rolagem.widget()` nos testes.

Igualdade:
- `tests/test_arestas_livres_guardadas_a3.py`: oráculo = `arestas_livres_da_laje` sem memória, depois de cada um de 12
  comandos sorteados (2 sementes); a lista devolvida é nova. Roteiro privado (DESEMPENHO/iu-f79, igual_a3.py): 0
  diferenças em 3.260 lajes de 3 obras (OBRA-3 R02, OBRA-1, OBRA-7) com comandos sorteados e desfazer.
- Inspector: 16 capturas do painel (nada selecionado, pilar, viga, laje, Esc, painel guardado de volta, grupos
  recolhidos, rolado até o fim, janela menor com rolagem) iguais pixel a pixel à main, e os máximos da barra de
  rolagem iguais. Testes do inspector e das propriedades da folha passam.

Medida (nuvem, xvfb, só planta, 12 por série, P50 / P95 ms até o quadro; main 3e2143f × ramo com IU.F79–F81):

| Comando | LAZER main | LAZER ramo | TÉRREO main | TÉRREO ramo |
|---|---|---|---|---|
| Esc | 107 / 138 | 26 / 30 | 15 / 16 | 15 / 18 |
| selecionar pilar | 54 / 61 | 46 / 51 | 23 / 208 | 27 / 444 |
| mover pilar 5 cm | 261 / 291 | 240 / 258 | 160 / 173 | 156 / 173 |
| mover viga 5 cm | 298 / 414 | 271 / 339 | 203 / 255 | 199 / 208 |
| grip do vértice | 336 / 442 | 297 / 361 | 229 / 256 | 210 / 232 |
| apagar viga | 333 / 368 | 301 / 374 | 239 / 260 | 219 / 241 |
| lançar pilar | 339 / 363 | 300 / 310 | 217 / 271 | 203 / 220 |

O P95 da seleção do pilar no TÉRREO (208 e 444 ms) é um só caso nos dois lados: o pré-aquecimento das cenas que cai
logo depois de abrir (item 7, outra frente).

O que sobra no comando do LAZER (cProfile, só proporções): `planta.aplicar` (vigas perto do que mudou, desenho das
figuras), os itens sujos da cena (`boundingRect` em Python, M1b) e a pintura de 85–100 ms (placa de vídeo, M1c).
O clique do lançar pilar refaz as referências do snap só quando o mouse não passou antes pela planta (no uso real elas
já estão prontas do movimento do mouse; a medida clica sem mover).
