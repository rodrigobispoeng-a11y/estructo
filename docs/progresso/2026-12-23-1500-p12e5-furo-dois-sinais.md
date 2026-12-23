## 23/12/2026 — P.12e5: furo de viga do edifício com momento dos dois sinais

No trecho do furo em que o momento muda de sinal, o dimensionamento do edifício só verificava o maior |Md|: o outro banzo ficava com
2 φ8 construtivos e o banzo comprimido do outro sinal não era conferido.

O que mudou:
- `furos.armar` faz as duas verificações pelo modelo de dois banzos (`VerifFuro.armadura` e `VerifFuro.oposta`); a viga só atende se o
  furo resiste com os dois sinais (`resiste`), e o erro VIG-10, o relatório «Verificar furo» e os avisos mostram os dois.
- O reforço de cada banzo leva as barras da verificação que pede mais área, com a maior ancoragem; os estribos, os da que pede mais.
- A calculadora de furo deixou a conta própria dos dois sinais e usa a do motor: mesmos resultados.

Muda o detalhe só das vigas com furo não dispensado em trecho de momento alternado: mais barras no banzo que antes era construtivo.

Testes: `test_vigas_p12e5_furo_dois_sinais.py`, com oráculo à mão; 1.267 testes de vigas e relatórios passaram. Revisão independente aprovada (5.184
casos da calculadora iguais antes e depois). Captura: `docs/capturas/P.12e5-furo-dois-sinais.png`. Empilhado no PR do V.6c4b2.
