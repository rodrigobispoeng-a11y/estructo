## 24/12/2026 — P.12e1c1 e PRE.5b: consolo no modelador e «Criar consolo»

**O que mudou**
- O consolo é um elemento do modelo (`estructo/modelo/consolos.py`), com as medidas numa família do edifício. É lançado com um clique na face do pilar ou no lado da viga (Vigas › Consolos),
  editado na janela ou no painel, e acompanha o hospedeiro ao mover, copiar, espelhar e apagar. Sai na planta, no 3D, no IFC e nos quantitativos.
- A «Consistência da planta» aceita a viga pré-moldada sobre o consolo e confere a cota dela. Onde falta, «Criar consolo» o põe no lugar e no nível certos, num apoio só ou em todos, com um
  Ctrl+Z; «Acertar o consolo» corrige o nível do que já existe. O dente mais curto que o consolo, em que a viga encosta, é acusado.
- O peso da peça pré-moldada inclui os consolos dela. Aviso PRE-15: os consolos ainda não saem na fôrma da peça, não são dimensionados e não entram no cálculo do edifício.
- Decisões na D-2831 e na D-2832.

**Testes:** `tests/test_consolo_modelo_p12e1c.py`, `tests/test_consolo_tela_p12e1c.py` e `tests/test_apoio_viga_pre5b.py`, com posições, cotas e pesos à mão. Em
`tests/test_apoio_viga_pre5a.py`, dois casos passaram a esperar também o «Criar consolo», que não existia.

**Revisão independente:** duas passadas. Reprovou na primeira por três erros: concreto e fôrma do consolo em dobro (ou zerados) quando a viga com dente o cobre; cota copiada no espelho
amarrada no vértice errado; e laje presa copiada fora do painel. Corrigidos, com seis achados menores. Na segunda, só o
clique na face de dentro do pilar em L, que lançava o consolo em outra face; corrigido, com teste.

**Capturas:** `docs/capturas/p-12e1c-planta.png`, `p-12e1c-janela.png`, `pre-5b-consistencia.png` e `pre-5b-3d.png`.

**Pendências**
- P.12e1c2: dimensionar e detalhar no processamento global. PRE.5c: viga na aba e sobre outra viga. PRE.6: excentricidade do consolo no pilar. PRE.16: consolo na fôrma da peça.
