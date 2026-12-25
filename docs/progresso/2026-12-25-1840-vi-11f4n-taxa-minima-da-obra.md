## 25/12/2026 — VI.11f4n Aço dos pilares comparado com a taxa mínima da obra

- Critério `pilares_taxa_minima` (17.3.5.3.1; padrão 0,4 %, sem mudança de resultado) no arranjo, na calculadora, no «Verificar seção» e no memorial.
- `tools/validar_obra.py` lê a taxa da LISPIL da obra e roda com ela (D-3290). O relatório do placar informa a taxa usada.
- `tools/bench/placar_aco_pilares.py`: aço dos pilares entre duas rodadas e os lances que seguem fora.
- D-3291: a OBRA-9 e a OBRA-13 foram dimensionadas no TQS sem os momentos.
- Testes: `tests/test_pilar_taxa_minima_d3290.py`, com as contas à mão.

Aço dos pilares na meta de 10 %, com 0,4 % e com a taxa da obra:

| Obra | 0,4 % | Taxa da obra (0,5 %) |
|---|---|---|
| OBRA-1 | 12 de 80 | 76 de 80 |
| OBRA-2 | 14 de 101 | 87 de 101 |
| OBRA-3 | 10 de 68 | 57 de 68 |
| OBRA-9 | 4 de 76 | 57 de 76 |
| OBRA-10 | 25 de 99 | 92 de 99 |
| OBRA-11 | 2 de 60 | 52 de 60 |
| OBRA-13 | 2 de 33 | 27 de 33 |

A OBRA-10 remontada limpa já usa 0,4 % no TQS e não muda. A OBRA-12 não tem listagem de pilares do TQS. As OBRA-4, 7 e 8 rodam à parte e o resultado
vai na conversa do PR.

Pendências: os lances esbeltos (λ perto de 90 e acima) das OBRA-1, 2, 3 e 10, em que o Estructo pede mais aço; os tracionados com menos aço (P20 da
OBRA-1, P6 da OBRA-11); P20 e P21 da OBRA-2, com comprimento de flambagem diferente do TQS.
