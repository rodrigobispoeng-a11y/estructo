## 12/12/2026 — VI.10b3h6 vigas do 04-TIPO_02 da OBRA-8: aço do RELGER de outra rodada (D-2120)

- Item: fila da VI.10b3h (vigas fora no 04-TIPO_02 da OBRA-8, 256 linhas na main de 12/12).
- Achado: o RELGER.LST da OBRA-8 é de 06/10/2026 e a VGESFS de 11/11/2026 (todas as plantas); o aço e o Vsd do TQS
  eram de outros esforços (V320, P21: reação 36,4 tf no RELGER × −13,4 tf na VGESFS).
- Mudou: `resultados_vigas.data_da_listagem`, `Relger.data`/`outra_rodada`; `comparar_vigas.ler_planta` marca o RELGER
  mais antigo que a VGESFS e as linhas de flexão e cisalhamento ficam informativas (D-2120, hipótese).
- Teste: `tests/test_comparar_vigas_relger_outra_rodada_d2120.py` (listagens sintéticas com data; mesma rodada continua
  contando).
- Medido: 04-TIPO_02 268/256 → 161 dentro / 169 fora.
- Pendências: cartão D-2120; as maiores diferenças de esforço que sobram (V325/V320/V333/V335 junto de pilares-parede:
  forças para cima que o TQS põe na viga pela linha da célula maciça que corre dentro dela, fila da D-1941).
