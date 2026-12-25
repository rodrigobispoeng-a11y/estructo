## 25/12/2026 — MET.24a: barra de aço por elementos finitos de casca

Pedido do Eng. Rodrigo: verificar perfis e soldas por elementos finitos. Esta fatia é o cálculo, sem tela.

- `estructo/aco/perfil_malha.py`: malha de cascas de I (também de mesas diferentes), U, T, L, tubos, dobrados e caixão; carga no centro de cisalhamento, sobre a alma,
  no meio da mesa ou embaixo.
- `estructo/mef/corrotacional.py`: a casca elastoplástica da MET.11 com grandes deslocamentos e rotações.
- `estructo/aco/perfil_mef.py`: tensões, modos de flambagem com nome (local, distorcional, lateral, flexão, flexo-torção), colapso e solda alma-mesa.

Conferências (`tests/test_aco_perfil_mef.py`, 44 testes): elástica do balanço de Bisshopp e Drucker; momento crítico com a altura da carga a 1 % (CS 300 × 62) e
2,5 % (VS 400 × 53, em que a alma se deforma); força crítica de colunas a 3,5 %; local, distorcional e flexo-torção a 2 % das faixas finitas; flecha de Timoshenko a 2 %; solda contra V·Q/I
a 3 %; momento de plastificação a 3 %; coluna torta contra o primeiro escoamento de Perry.

Achado no caminho: o centro de cisalhamento do U laminado pela linha média de espessura constante ficava 3 mm longe demais da alma; a mesa que afina entra agora em degraus.

Revisão independente: reprovou a primeira versão por três erros contra a segurança no colapso, corrigidos e com teste. O apoio nó a nó virava engaste com a seção
inclinada (momento lateral 40 % alto; agora 1,264 contra 1,260 da plastificação); a barra torta sumia quando os seis primeiros modos eram das chapas; e só um
lado da imperfeição era calculado (U 8" comprimido: 1,12 num lado e 0,96 no outro).

Tempo: 10 a 60 s por barra num núcleo, quase tudo no colapso; dobrado largo e fino, até uns 3 minutos. A tela roda em segundo plano, com progresso e cancelar.

Pendências: MET.24b (tela e memorial) e MET.24c. Hipóteses e diferenças para a norma na D-3190.
