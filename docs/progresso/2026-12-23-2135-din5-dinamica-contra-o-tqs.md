## 23/12/2026 — DIN.5: dinâmica do vento comparada com o TQS (EST-OP-DIN-16)

- **Rodada:** modelo de cargas de 20 pavimentos no TQS V26.8 do notebook, com a análise dinâmica ligada pela API e o resto no padrão dele.
- **Resultado:** 10 frequências a 0,14 %, massa a 0,07 %, ξ a 0,2 %, acelerações de pico a 0,1 %.
- **Padrões trocados pelos do TQS:** `vento_dinamica_massa_variavel` 0,3 → 1,0 e o critério novo `vento_dinamica_xi_largura` («linha»; «fachada» segue
  a norma ao pé da letra). ξ interpolado em reta na altura (era ln h).
- **Medida depois da troca:** ξ 2,09 e 2,05 nas forças; total dinâmico 1,45 vezes o estático (era 1,37 e 1,41).
- **Testes:** `tests/test_vento_dinamico_din.py` (ξ da rodada como medida externa).
- **Pendências:** DIN.6, forças dinâmicas no pórtico e vento sintético do TQS (D-2761, D-2762).
