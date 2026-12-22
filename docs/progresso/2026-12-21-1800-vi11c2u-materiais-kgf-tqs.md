## 21/12/2026 — VI.11c2u: resistências do cálculo das vigas em kgf/cm² como o TQS (D-2429)

- Item: fila da frente A, «As 1–3 % abaixo do TQS nas seções de várias camadas» (D-2424, regra não achada) e os 4 Asw
  da meta apertada de aço da geometria (2,2 × 2,0 cm²/m).
- Causa (RELGER do TQS V25): o TQS lê «fck=300.kgF/cm2» e o CA-50 como 5000 kgf/cm²; em MPa, 29,42 e 490,3. O VRd2
  listado, invertido pela 17.4.2.2, dá a altura útil 1,8 % menor em todas as vigas com fck = 30, e a do Estructo com
  29,42. Experimento: As TQS/Estructo mediana 1,017 → 1,000, fora de 2 % 107 → 9 de 264.
- O que mudou: critério `vigas_materiais_kgf_tqs` (sim, como o TQS): `dimensionamento.materiais_do_calculo` converte
  fck, fyk e fywk de classe só no cálculo da viga; o detalhe segue com os nominais; a memória de cálculo mostra as
  resistências do cálculo. Seis oráculos antigos (C30/CA-50 da classe) presos pela fixture
  `vigas_materiais_classe_antes_d2429`, sem mudar oráculo.
- Placar: geometria (placar20) aço até 2 % 167 → 232/260, apertada 256 → 259/260, total fora 40 → 37; obra-padrão
  (placar83) aço até 2 % 391 → 500/536, o resto igual.
- Pendências: Tipo V7 vão 2 Asw 1,88 × 1,70 (geometria); pilares, lajes e fundações em kgf/cm² (fatia própria).
