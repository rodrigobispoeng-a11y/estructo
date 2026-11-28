## 28/11/2026 — T.1b1: grelhas do Guilherme-Anna

- Levantamento do processamento global do edifício real importado (somente esforços): o pórtico e as grelhas do
  01-SUBSOLO e do 02-FUND-TERREO param nas molas sem fórmula (G7 de viga inclinada, pilar vinculado no solo em planta
  elevada, P1: T.1b2); 02-TERREO, 03-COBERTURA e 04-ATICO não montavam (nervuradas «sem a fôrma bidirecional», nó sem
  barra); a montagem da Central travava no Clipper.
- `tqs/ldf.py` lê o `TRELICADA '<catálogo>' '<bloco>'` do NERV; `tqs/importar_ldf.py` cria a laje «Treliçada» com o
  comprimento do bloco e as peças cortadas; vigotas na direção conferida com a TREFER.LST (D-792; contraria a D-521,
  que ficou para a nervurada sem treliça, a confirmar).
- `analitico/grelha.py`: nervurada unidirecional pela malha da treliçada (D-792) e pilar que nasce sobre pilar apoiado
  só no de baixo (D-793, aviso K3-SOBRE-PILAR).
- `modelo/enchimentos.py`: vazio contínuo (sem área) não é peça nos ENC-02/03.
- Resultado (verificação manual no edifício real, fora do repositório): as cinco grelhas montam sem erro; avisos de enchimento só ENC-04 (peças de 6,5 cm cortadas pelo TQS).
- Testes: `test_grelha_nervurada_unidirecional.py` (4), `test_grelha_pilar_sobre_pilar.py` (4), um em
  `test_avisos_enchimentos.py`, um em `test_tqs_edificio_pasta.py`; grelha, TQS, LDF e enchimentos passaram.
- Revisão (1ª rodada, reprovada): o pilar só encostado e o vinculado no solo também perdiam o apoio. Corrigido
  (centroide dentro do outro, só «Pilar, …»), com dois testes.
- Pendências: T.1b2 (molas sem fórmula); D-521 × D-792 para a nervurada unidirecional sem treliça.
