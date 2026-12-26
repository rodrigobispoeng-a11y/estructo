## 23/12/2026 — VI.11e4b: flecha da treliçada junto do furo como o TQS (D-2631)

- **O que mudou:** a vigota com a borda lateral do furo dentro dela entra na grelha como duas barras retangulares (a cortada, até o meio do
  bloco, e a sobra, de viga a viga), e a vigota do outro lado do furo guarda a mesa inteira. Critério `grelha_trelicada_sobra_no_furo`.
- **Medido (EST-OP-LAJES-UNF, Piso 2, aço do TQS):** flecha das vigotas ao lado do furo de +24 e +27 % para −0,4 e −0,6 %. Placar do modelo:
  9 → 5 grandezas fora de 1 248; esforços 594 de 594 na meta.
- **Armadura:** o momento da sobra soma na vigota inteira do mesmo lado, porque não há treliça na sobra.
- **Sem efeito fora do caso:** a grelha do EST-OP-LAJES (furo na face das vigotas) fica idêntica.
- **Testes:** `tests/test_trelicada_sobra_no_furo_d2631.py`; o da D-2559 passou a fixar o critério novo em 0.
- **Pendências:** vigotas justapostas na grelha não linear (VI.11e5).
