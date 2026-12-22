## 22/12/2026 — VI.11e3e5: viga ao lado de nervurada unidirecional sem mesa na rigidez, como o TQS (D-2551)

- Na grelha e no pórtico a viga ao lado de nervurada unidirecional usa a inércia da alma; a mesa da capa segue na flexão da viga.
  Critério `portico_mesa_nervurada_uni_retangular`, ligado por padrão.
- Conferido com o FOR0003M.GRE, o FOR0001.POR e o RELGER do modelo-padrão.
- Muda os esforços das obras com nervurada unidirecional, com ou sem as peças lançadas.
- Placar contra o TQS: 659/185 → 841/3; reações e esforços com todas as linhas em até 1 %.

**Pendências:** dimensionamento da laje (VI.11e3e3); negativo na ponta da V6 da Cobertura (2,15 contra 1,57 cm²), causa não vista.
