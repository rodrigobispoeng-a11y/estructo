## 28/11/2026 — Editor de armaduras: «Mover ferro» pela extremidade com valor (VIFM do TQS V26)

- Comando novo «Mover ferro» no grupo de ferros do editor (ícone próprio `mover_ferro.svg`), no ritual do TQS:
  «Selecione o ferro (extremidade)» e «Valor a mover (cm) ou ponto». O ferro inteiro anda no alinhamento do trecho reto
  mais longo, no sentido da extremidade clicada (+ para fora dela, − para dentro); com o ponto, a extremidade vai à
  projeção dele no alinhamento. Forma e comprimento não mudam; sem encaixe no cobrimento (o valor é exato).
- Domínio: `mover_ponta.mover_ferro_por` e `mover_ferro_ate` (direção comum com o traspasse em `_para_fora`).
- Testes: `tests/test_mover_ponta_traspasse_25_11.py` (2 novos, oráculo à mão no bloco). Captura:
  `docs/capturas/mover-ferro-vifm.png` (N2 antes e depois de −40 cm pela ponta da direita).
- Pendências do mapa: Impor bitola (reprocessa a viga com φ por apoio e por vão; mexe no cálculo, vai com oráculo
  próprio), destaque seção ↔ detalhe no pilar.
