## 13/12/2026 — AT.3: desaprumo fora do pórtico, como o TQS (D-2242)

- Rodada EST-AT1-DESAPRUMO no TQS V26: edifício de teste do CT-D4 sem vento, montado pela ponte com os critérios de
  fábrica (`--limpos`), em segundo plano e sem caixa de erro. O TQS não gera caso de desaprumo (CARRPOR, DESA com
  0 casos, como nas obras do escritório). O Mig do PORALF é igual ao do Estructo (40,0 tf·m).
- Cartão do Eng. Rodrigo (19h33 UTC): «Como o TQS: sem desaprumo». Critério novo `desaprumo_no_portico` (padrão 0);
  com 0, o desaprumo fica só no aviso DESAPRUMO-FORA, com o momento de cada direção.
- Teste `test_desaprumo_fora_d2242.py` (Mig pela soma das cargas, à mão). Oráculos antigos com o fixture
  `padroes_antes_da_d2240`.
