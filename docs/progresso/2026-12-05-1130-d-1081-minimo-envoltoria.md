## 05/12/2026 — D-1081: momento mínimo só pela envoltória mínima, como o TQS

- Thread «Igualar aço do P10 ao TQS», depois da D-1080 (rigidez κ padrão, PR #921).
- Critério `pilares_minimo_so_envoltoria` (Pilares, 2ª ordem local), padrão sim: a seção intermediária
  (15.8.3.3.5) leva os M1d,A reais das duas direções juntos; o M1d,mín fica só na envoltória mínima (11.3.3.4.3 e
  15.3.2, flexões compostas normais isoladas), que não muda. Não = comportamento anterior.
- Evidência: LISPIL.LST do TQS (R4 da CT-D4) dimensiona o Tipo #1 do P10 com o mínimo numa direção só.
- Efeito medido no P10 da CT-D4 em C25, sem uniformização (κ + D-1081): Tipo #1 4 ø12,5, Tipo #2–#4 e Cobertura
  4 ø10 (iguais ao TQS); Piso 1 8 ø10 e Pisos 2–3 6 ø10 (um pouco abaixo do TQS).
- Memória do pilar: rótulo «M1d,A (real; o mínimo fica na envoltória mínima, 15.3.2)» quando o mínimo não entra.
- Testes: `tests/test_pilar_minimo_envoltoria_d1081.py` (oráculo à mão) e caso novo no
  `test_memorial_m8_segunda_ordem`; casos antigos montados com o mínimo na seção intermediária fixam o critério em
  não (nenhum oráculo mudou).
- Decidida pelo Eng. Rodrigo no cartão (05/12/2026 14h43 UTC): «Sim, só pela envoltória».
