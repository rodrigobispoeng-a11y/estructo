## 24/12/2026 — PRE.5a: a cota da viga pré-moldada no apoio

**O que mudou**
- «Consistência da planta» confere cada apoio das vigas pré-moldadas (`estructo/modelo/apoios_pre_moldados.py`). No topo do pilar que termina na planta, o
  fundo da viga (ou do dente) deve ficar a altura do aparelho de apoio acima do pilar. No pilar que continua e na lateral de outra viga, diz o nível do consolo que
  falta.
- A viga fora da cota se corrige na própria janela: «Acertar o topo do pilar», «Mover a viga» ou «Criar dente Gerber», num apoio só ou em todos, com um
  Ctrl+Z. A correção que estragaria um apoio já certo não aparece.
- O dente que cobre o pilar assenta no topo dele: a peça, o 3D, o peso e a fôrma vão até a face externa. Antes, a peça era cortada na face.
- Central: avisos PRE-13 (sem consolo) e PRE-14 (fora da cota). Critério novo: altura do aparelho de apoio, 1 cm. Decisões na D-2830.

**Tempo:** em 120 vãos (132 apoios, 12 vigas), a janela confere e ensaia as correções em cerca de 0,15 s, só quando é aberta. Medido no contêiner.

**Revisão independente:** reprovou na primeira passada por cinco erros: dente mais curto que o pilar dado como certo; correção que não resolvia vãos de
alturas diferentes; valor antigo aplicado com o modelo alterado; dente que não cabe deixava a viga entrar no pilar; e dente oferecido e depois recusado. Na
segunda passada, mais um: correção oferecida quando a medida vem de uma exceção da repetição. Todos corrigidos, com teste para cada um e um sorteio de 300
pórticos. Com a última correção simulada, o revisor aplicou cerca de 12.200 correções sorteadas sem falha.

**Testes:** `tests/test_apoio_viga_pre5a.py` (cotas, dente e peso à mão) e `tests/test_apoio_viga_tela_pre5a.py`.

**Pendências**
- PRE.5b: «criar consolo», viga sobre consolo, sobre a aba e sobre o topo de outra viga; depende da P.12e1c.
- Conferir na PRE.2 a altura do aparelho nos critérios de fábrica do TQS.
