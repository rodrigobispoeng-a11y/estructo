## 24/12/2026 — PRE.16c — Armadura da viga pré-moldada por peça

- **O que mudou:** no edifício pré-moldado, cada vão de viga sai como uma peça: barras de baixo e de cima, pele, estribos por faixa, estribos das mesas,
  dente (ou apoio) com tirante, costura, suspensão e estribos, e a fôrma ao lado. Peças iguais saem no mesmo desenho.
- **Onde:** `vigas/peca_unica.py` e `vigas/ponta_pre_moldada.py` (cálculo), `aplicacoes/viga_pre_moldada_armadura.py` (dados do modelo) e
  `aplicacoes/viga_pre_moldada_desenho.py` (prancha). Dois critérios novos: força horizontal no apoio e espaçamento dos estribos do dente.
- **Conferência:** contas à mão nos testes; com a viga 20 × 70 da obra de referência, os estribos saem iguais aos do TQS (8, 23 e 8 c/12,5, C = 175).
- **Mudou num teste:** a viga I deixa de levar a tarja «SEÇÃO NÃO CALCULADA», porque agora é armada pela seção real; a calha continua com ela.
- **Pendências:** D-2821 (hipóteses e o que falta conferir no TQS).
- **Revisão:** três rodadas. As duas primeiras reprovaram: laços do dente fora da alma da viga I, suspensão e torção da aba, estribos no apoio sem
  recorte e no trecho engrossado, torção do pórtico com o cortante e emendas na mesma seção. Tudo corrigido com teste. A terceira aprovou o cálculo e
  pediu um acerto de desenho na faixa curta de estribos, também feito e testado.
- **Captura:** `docs/capturas/pre-16c-folha.png`.
- **PRE.16a e PRE.16b:** aprovadas pelo Eng. Rodrigo em 24/12/2026 («Visual ok»).
- **Pedido do Eng. Rodrigo (24/12/2026):** armadura negativa acima do gabarito, como nas vigas em concreto armado. Feito e testado; a fôrma ao lado passa a alinhar pelo topo.
