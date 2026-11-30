## 28/11/2026 — Q.4d Peso do solo sobre o bloco

- **O que mudou**: o solo sobre o topo do bloco entra como carga permanente junto do peso próprio (D-700, hipótese
  conservadora). Critério novo `blocos_gama_solo` (Fundações, 18 kN/m³, faixa 10 a 25). Campo `altura_solo` no
  `BlocoEstacas` (None = desnível do topo abaixo da planta, o terreno na cota da planta); `contrato.Bloco.solo` (kPa) e
  `peso_por_volume` (γ + γs·hs/h) com `fator_do_peso` (o solo SAI da combinação das permanentes favoráveis, D-206),
  usado no peso próprio de R1/R2, grelha, placa, sólido e CEB-70. O processamento
  global e o «Calcular» do bloco passam o γ do critério; a janela do bloco ganhou «Solo sobre o bloco pelo DFS» e a
  altura informada; a calculadora avulsa, «Solo sobre o bloco».
- A parte «cargas do processamento do Estructo» do item já existia (combinações do pórtico por bloco, D-650).
- **Testes**: `tests/test_blocos_solo_sobre.py` (9, oráculos à mão: 152 kN, +18 kN por estaca, 31,535 kN, −80 kN na favorável);
  `test_blocos_criterios` conta 22 critérios de blocos (+1). Testes de blocos afetados passando.
- **Captura**: `docs/capturas/Q.4d-solo-sobre-o-bloco.png`.
- **Pendências**: D-700 (o TQS considera o solo automaticamente? com qual γ e altura?); solo como pressão na face de
  cima no sólido em vez de força de volume, se o Q.7 mostrar diferença.
