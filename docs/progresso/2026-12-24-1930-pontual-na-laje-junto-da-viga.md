## 24/12/2026 — Auditoria do código: carga pontual na laje perto da viga não chegava inteira ao pórtico

- A grelha reparte a carga pontual da laje nas três pontas de barra em volta dela (D-461). Quando uma das pontas é a de uma
  barra de viga, a parcela ia só à viga da grelha: a transferência leva ao pórtico as forças das barras de laje, e o pórtico
  não a recebe direto porque ela é da laje. Caso base, 100 kN em (0,30; 1,20): 42,9 kN no pórtico. Vale também para a
  cobertura, a região de carga e o reservatório, e para os Modelos IV e VI.
- `cargas.PAPEL_DA_LAJE` marca a parcela e `transferencia` a leva à mesma viga do pórtico, com o momento do transporte. A
  grelha não muda.
- Oráculo: 100 kN em (x, y) acrescenta F = 100, Σ F·y = 100·y e Σ F·x = 100·x ao pórtico.
- Os sete modelos da obra-padrão não têm carga assim: nada muda neles. Muda a obra com carga pontual, de região ou de
  cobertura na laje junto de viga: pilares, vigas e fundações passam a receber a carga toda.
