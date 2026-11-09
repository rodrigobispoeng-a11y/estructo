# Aceite do G02 — Shell Conceito A e prova de visualização

**09/11/2026 • Item I.6b do ROADMAP • PLANEJAMENTO 16 • Estado: ACEITO pelo Eng. Rodrigo em 09/11/2026 (14h37)**

O aceite veio sem resposta separada a D-25 a D-29: as hipóteses seguem como adotadas, abertas em `docs/DUVIDAS.md`
até o Eng. Rodrigo confirmar ou mudar alguma.

O G02 exige, pelo PLANEJAMENTO 16:
- seleção e cortes;
- picking de barras;
- latência edição→3D;
- desempenho nos conjuntos de 1 mil, 10 mil e 100 mil elementos;
- ADR do renderer.

Este documento diz o que foi entregue, onde está e o que fica aberto. O roteiro para conferir no PC está em
`docs/TESTAR.md`, seção "I.6".

## 1. Entregas

| Exigência | Entrega | Item | Testes / evidência |
|---|---|---|---|
| ADR do renderer | ADR-0005 aprovado em 09/11/2026: VTK no Qt | I.2 | `docs/decisoes/ADR-0005-renderer-3d.md` |
| Desempenho 1k/10k/100k | Ensaio VTK × three.js no Predator (RTX 3070). No VTK, quadro p95 de 1,2 ms com 10 mil e 3,7 ms com 100 mil (1,2 milhão de triângulos); as quatro metas provisórias foram cumpridas | I.2 | `docs/hardware/ensaio-renderer.md` |
| Cena 3D por diferença | `Cena3D` com sólidos por extrusão (área, volume e centroide com oráculo manual) e triangulação com furos; só os elementos da diferença são refeitos | I.1, I.3a | `tests/test_cena3d.py`, `tests/test_triangulacao.py` |
| Vista 3D no shell | Tela inicial (Estrutura 3D) e janela 3D do modelador. Três modos: isolado, vizinhos esmaecidos e edifício. Também órbita, pan, zoom ao cursor, enquadrar, cubo de orientação, vistas padrão e ortogonal | I.3 | `tests/test_vista3d_vtk.py`, `tests/test_vista3d_widget.py`; capturas `I3-vista3d-*.png` |
| Picking de barras | Buffer de IDs, raio de 5 px, e o acerto no pixel vence. A barra fina é escolhida entre muitas, também depois do corte. Os pavimentos esmaecidos não pegam o clique | I.4a | `tests/test_vista3d_vtk.py` |
| Seleção cruzada | Clique e Ctrl+clique no 3D; a seleção vai para a árvore, o inspector e as outras vistas 3D, e volta | I.4b | `tests/test_vista3d_widget.py` |
| Ocultar, isolar, transparência | Valem por vista, como as vistas temporárias do Revit (D-27) | I.4 | idem; captura `I4-vista3d-selecao-corte.png` |
| Cortes | Plano de corte horizontal no topo do pavimento ativo, que acompanha a troca de pavimento. Caixa de corte em volta do que aparece. As duas se manipulam na tela | I.4b | idem |
| Latência edição→3D | Medida no Predator com 2 vistas 3D abertas, p95: edição 39 ms, Ctrl+Z 51 ms, pavimento inteiro 83 ms, tipo com 20 repetições 38 ms. Seleção depois do corte: 6, 5 e 19 ms, com 30/30 acertos. Tudo dentro de O2/O3 | I.5 | `docs/hardware/latencias-vista3d.md`, `tests/test_latencias_vista3d.py` |
| Janela própria e cor (parte do G.2) | Vista 3D em janela separada, para outro monitor; segue a seleção, as diferenças e o projeto. Cor por elemento, por vista (VIS-05) | I.6a | `tests/test_vista3d_widget.py`, `tests/test_vista3d_vtk.py`; captura `I6-vista3d-janela-cor.png` |
| Seção cortada e estilos (pedido de 09/11) | Seção cheia, com cor e hachura configuráveis, no plano e na caixa de corte (área conferida à mão). Caixa Estilos de visualização: cor e transparência por tipo, para todos e para os selecionados; estilo gravado no projeto (VIS-06, VIS-07) | I.6c, I.6d | `tests/test_secao_corte.py`, `tests/test_estilo3d.py`, `tests/test_vista3d_vtk.py`, `tests/test_vista3d_widget.py`; capturas `I6-vista3d_secao*.png`, `I6-estilos_3d.png` |

Cada item passou pelo revisor independente; os reprovados (I.4b, I.5) foram corrigidos e aprovados na rodada seguinte.
A suíte inteira passa na nuvem, e a do notebook é conferida depois de cada mesclagem.

## 2. O que precisa da sua decisão neste aceite

| Ponto | Hipótese adotada | Pergunta |
|---|---|---|
| D-25 | Canto 1 do pilar em x e y mínimos, anti-horário; "Face superior" da viga = linha à esquerda do sentido do eixo | É a convenção do TQS? |
| D-26 | Vizinhos esmaecidos = só o pavimento de baixo e o de cima; os demais ficam ocultos; o isolado mostra os pilares que sobem do piso | Prefere todos os outros esmaecidos, ou os pilares que chegam ao piso? |
| D-27 | O clique passa pelo esmaecido; elemento criado durante o isolamento fica escondido; ocultar, isolar e cor são por vista | Mantém? |
| D-28 | Pavimento inteiro editado: mesmo limite da replicação, 500 ms pelo p95 | Confirma o limite? |
| D-29 | Estilo 3D gravado no projeto e igual em todas as vistas; hachura medida no modelo (5 cm); seção cheia só nos opacos | Prefere estilo por vista ou hachura de tamanho fixo na tela? |

## 3. O que fica aberto (não impede o G02)

| Aberto | Onde entra |
|---|---|
| G.2 completo: anotação com captura gravada na pasta Anotações e corte em qualquer direção (caixa girada) | G14V |
| Navegação com o mouse numa janela visível no Predator: os testes rodam fora da tela, então órbita, zoom ao cursor e arrasto dos cortes só se conferem à mão (passo 2 do roteiro) | Este aceite, à mão |
| ~60 quadros/s com p95/p99 numa janela visível (O3): o ensaio mediu o quadro fora da composição do Windows | G14V |
| Planta 2D de lançamento sincronizada com o 3D | G05A (Fase J) |
| Tags `ui-a-aceito` e `g01-aceito` ainda não enviadas | Eng. Rodrigo |

## 4. Próximo

Com o aceite, o ROADMAP segue para a Fase J (G05A): planta de lançamento com o 3D simultâneo. A marca sugerida
para esta versão é `g02-aceito`.
