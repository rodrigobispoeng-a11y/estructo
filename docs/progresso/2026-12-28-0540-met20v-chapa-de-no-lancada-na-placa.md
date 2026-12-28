## 28/12/2026 — MET.20v: chapa de nó lançada pelo projetista soldada na placa de base

- A macro «Chapa de nó» no pé do pilar com placa de base lançada solda-se também na placa, desvia dos chumbadores e contorna o que estiver no plano dela, como a chapa típica (D-3757).
- Ela se refaz quando a placa nasce, muda de medida ou é apagada; um Ctrl+Z desfaz tudo.
- A conta da base passa a levar a força da barra por essa chapa, com a espessura e a solda da macro.
- As regras do pé da chapa saíram de `nos_tipicos` para `base_do_no`, e as duas usam o mesmo código. As chapas típicas não mudaram.
- Revisão independente: a barra presa por duas chapas contava em dobro na base, e a espessura mudada na própria placa não refazia a chapa de nó. Corrigidos, com teste.
- Capturas: `docs/capturas/met20v-*.png`, por `tools/bench/capturar_met20v.py`.

Pendência: a resistência da chapa lançada não sai no relatório das chapas de nó, como já era.
