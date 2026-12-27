## 26/12/2026 — VI.11l5: negativo entre lajes maciças em níveis diferentes

- A Cobertura da OBRA-13 parava no dimensionamento das lajes e ficava sem armadura nas oito lajes. Causa: na viga de desnível entre uma maciça de 15 cm e
  outra de 10 cm, as duas barras do negativo usavam o maior momento com a altura da laje mais fina.
- Cada barra usa agora o momento e a altura da laje dela, como o TQS (D-4170). Na laje de 15 cm: 6,22 cm²/m, contra 6,17 do TQS.
- Um momento que não cabe recusa só a laje, e não o pavimento. O motivo mostra o momento e a espessura.
- Dois casos ficavam sem aviso e agora avisam: a recusa no negativo de uma laje recortada, e a vizinha cujo negativo estava guardado na laje recusada.

Testes: `tests/test_laje_negativo_no_desnivel_d4170.py`, com a área de aço à mão; `tests/test_franca_fr4c_negativo_desnivel.py` na forma nova da chamada.

Medida nas outras obras (1, 2, 3, 5, 6, 9, 10, 11, 12, 14 e 15): nenhuma muda; só o texto do motivo da recusa da L501 da OBRA-6 e da L1 da OBRA-9.

Obras já processadas: processe de novo as que têm lajes maciças vizinhas em níveis diferentes.

Pendências: γn da laje em balanço (D-4172, VI.11l6); negativo do desnível em faixas a armadura que muda entre execuções iguais e a barra de canto que passa do contorno da recortada (VI.11l7);
espessuras diferentes no mesmo nível (D-4171).
