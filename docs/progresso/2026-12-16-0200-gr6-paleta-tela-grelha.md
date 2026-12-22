## 16/12/2026 — GR.6 Cores da tela do desenho da grelha na paleta do TQS

- Medido na tela do editor gráfico de grelhas do TQS V26 (notebook, cópia do GRE0003.DWG do modelo-padrão, só leitura;
  janela capturada por PrintWindow em segundo plano, sem tomar a tela do Eng. Rodrigo; editor fechado sem gravar, cópia
  conferida por hash e apagada). Em cada nível, as cores dos pixels que só ele ocupa (`tools/bench/cores_tela_gre.py`):
  a cor da tela é função só da cor da tabela (D-2340 resolvida). Nível 237 (barras rígidas das lajes): amarelo.
- `desenho_grelha.PALETA_TQS` e `rgb_na_tela`; a janela pinta a grelha em RGB (não mais pela ACI); `gre_json_png` usa
  a mesma paleta. Mudam na tela: nós 1 (amarelo → vermelho), ELA 236 (verde → laranja), vigas do nível 4 (azul ACI →
  (0, 128, 255)), rígidas 2 (branco → amarelo, pela regra), trecho I40 238 (ciano → vermelho, pela regra), cargas 11
  (verde → verde-escuro), chamadas 12 (RGB exato). O DXF não muda.
- Teste com oráculo: tests/test_desenho_grelha_gr6.py (valores medidos escritos no teste); o teste do GR.5 passa a
  conferir o RGB (o «mesmo azul das vigas do nível 4» não se confirmou: o 4 sai (0, 128, 255), o 12 (50, 50, 255)).
- Roteiros: tools/bench/eag_tela.ps1 (captura e zoom no EAG em segundo plano), tools/bench/cores_tela_gre.py.
- Achado para a fila (GR.7): no GRE0003 a laje central vai aos níveis 51/52/84 com rígidas 62/63, I40 73/74 e o
  contorno no 240; o Estructo põe tudo no 233/237/238.
- Pendência: ok visual do Eng. Rodrigo (muda tela).
