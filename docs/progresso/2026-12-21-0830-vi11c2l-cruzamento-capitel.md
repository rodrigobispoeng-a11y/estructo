## 21/12/2026 — VI.11c2l: no capitel, o cruzamento além da ponta de 1 cm guarda o nó (D-2420)

- Item: fila da frente A (obra-padrão × TQS), geometria Piso 1: P7 lance 1 (girado 45° no capitel), |M| do eixo menor
  0,22 × 2,84 kN·m.
- Causa: o momento da grelha no P7 vinha espelhado pela diagonal (bloco do pilar girando em torno de y, no TQS de x)
  porque faltavam dois nós de cruzamento 4,5 cm antes da face, que a regra do pilar sem viga no meio da laje (D-1071)
  tirava. No capitel o TQS só tira o cruzamento dentro da ponta de 1 cm (P6, 0,5 cm da face).
- O que mudou: critério `grelha_cruzamento_ponta_capitel` (padrão sim) em `cruzamentos_junto_ao_pilar`.
- Placar (geometria, placar11): reações na meta 122 → 124/124, apertada 106 → 108; esforços na meta 720 → 725/744,
  apertada 680 → 698; aço na apertada 250 → 249/260. Obra-padrão igual (placar76). P7 lance 1 eixo menor 0,22 → 1,92 (TQS 2,84).
- Pendências: resto do eixo menor do P7; P6 lance 1 eixo maior (3,30 × 3,04); faixas e células; P8.
