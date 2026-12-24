## 24/12/2026 — CAL.19b: «C=…» sobre a medida na barra de cima muito curta (V125 e V134 da OBRA-2)

- Causa: com duas filas de barras com gancho numa viga muito curta, a medida da fila de dentro não tinha lugar ao longo da barra fora da
  chamada em duas linhas da fila de fora.
- Mudou: só nesse caso as filas de fora sobem de 0,90 para 1,05 cm de papel, e o texto fica a 1 mm do outro. As outras vigas não mudam.
- Medido na OBRA-2 com o dimensionamento anterior: mudam V125, V133, V134 e V136; encontros de texto de 97 para 95.
- Testes: `tests/test_viga_curta_valor_de_cima_cal19.py`, conta à mão.
- Fica na fila: na viga de menos de 1 m, a chamada mais larga que a barra encosta na medida do gancho (V117, V129 e V137 da OBRA-2).
- Aprovação visual: o Eng. Rodrigo aprovou em 24/12/2026 (19h25 UTC) as capturas de antes e depois.
