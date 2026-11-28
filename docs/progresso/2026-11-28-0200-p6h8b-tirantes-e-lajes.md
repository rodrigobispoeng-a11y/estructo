# 2026-11-28 02h00 — P.6h8b: cortina com tirantes e lajes dos subsolos

- `dimensionamento.fases_atirantadas_travadas`: escavação pelas fases de tirantes do app; final «Travada pelas lajes»
  com as lajes e só as linhas permanentes, em repouso (D-688, decidida pelo Eng. Rodrigo).
- Sai o erro da D-686 a; entra a recusa de linha de tirantes na mesma profundidade de uma laje.
- Reações das lajes seguem para o pórtico (P.6h7b, sem mudança).
- Oráculo: caso C12 no MuroCalc (aba Fases editada), números iguais: ficha 3,70 m, Md 103,52, Vd 104,35, Mk 73,94,
  deslocamento 15,8 mm, 15 ø10 + espiral ø8 c/10.
- Testes: `tests/test_cortina_p6h*.py` (92 passam).

D-688 decidida pelo Eng. Rodrigo (28/11 01h57 UTC): «Pelo caráter do tirante».
