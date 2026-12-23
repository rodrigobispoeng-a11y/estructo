## 23/12/2026 — VI.11e3h: nervurada unidirecional com furo e com capitel, e vigota cortada de um lado só, como o TQS

O Estructo recusava a nervurada unidirecional com furo ou capitel. O modelo-padrão de lajes ganhou os dois casos (`--uni-furo`), que
rodaram no TQS V26.8 do notebook, e a malha, as cargas, a rigidez e o aço foram lidos dele.

- Malha (D-2556 e D-2557): igual à do .GRE, linha a linha, nas seis lajes do Piso 1. Critério `grelha_nervurada_uni_macicos_tqs`, ligado.
- Cargas e rigidez (D-2558): 1 357 de 1 371 cargas de barra iguais, as outras 14 a 0,5 %. As barras do capitel levam os divisores dele.
- Aço (D-2558): 75 faixas positivas de −2,3 a +3,0 %; 107 negativas com o mesmo aço. A nervura para no furo, com dobra; barras das
  regiões maciças nas duas direções; de cima só junto do furo que pede.
- Vigota da treliçada cortada de um lado só (D-2559): para no meio do último bloco. Placar do modelo: 15 → 9 fora de 1 248.
- Memória: trecho da nervura cortada, barras de cima junto do furo, faixas maciças em tabela à parte e o capitel no memorial.
- Plantas: a faixa de uma barra só não leva mais o texto «(0)». Vale para todas as lajes.

Capturas: `docs/capturas/VI.11e3h-*.png` (`tools/bench/capturar_plantas_lajes.py`). Testes: `test_grelha_nervurada_uni_cargas_d2558.py`,
`test_laje_nervurada_uni_furo_aco_d2558.py` e `test_trelicada_furo_no_bloco_d2553.py`.

Revisão independente: reprovou na 1ª rodada por casos fora do modelo medido, corrigidos com teste em
`test_laje_nervurada_uni_fora_do_medido_d2558.py`: capitel afastado da viga e furo de junta a junta derrubavam o pavimento (agora só a
laje é recusada); capitel junto de viga de borda sem a mínima negativa; estribo da nervura cortada invadindo o furo com carga maior;
barras do capitel sobre as da faixa da ponta.

Pendências: capitel fora do canto e furo junto da borda seguem na malha antiga e recusados no dimensionamento; estribo da faixa maciça
estreita só com aviso.
