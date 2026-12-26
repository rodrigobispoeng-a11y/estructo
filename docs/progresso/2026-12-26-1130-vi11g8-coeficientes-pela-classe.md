## 26/12/2026 — VI.11g8: coeficientes do concreto pela classe em vigas, lajes e fundações (revisão da D-2429 e da D-2430)

Item: VI.11g8 (`docs/roadmap/23-vi.md`).

- **O que muda:** com o fck lido em kgf/cm² como o TQS, só o fcd leva o valor convertido. ηc, αc, λ, εcu e o limite de x/d da flexão de vigas, lajes e sapatas saem da classe, como a VI.11g7 fez nos
  pilares. O αv2 das sapatas e dos blocos também, como a D-2434 fez nas vigas; em C30 ele reproduz os limites do BLOCO.LST.
- **Erro no motor de sapatas do SapataCalc:** o bloco comprimido não levava o ηc (NBR 6118:2023, 8.2.10.1). Em C50 a tensão estava 7 % acima, contra a segurança. Só aparece em sapata acima de C40.
- **Placar:** EST-OP-CAR (vigas e lajes em C50) 34 linhas fora em 3.541, como antes; 195 linhas de aço das vigas mudam centésimos, com o desvio médio de 0,778 para 0,786 %. O placar de C50 não decide entre as
  duas leituras; a evidência é a dos pilares em C70. EST-OBRA-PADRAO: 20 fora em 4.977, como antes; o aço dos blocos B1 a B3 muda 0,05 %. GEOMETRIA-2 igual.
- **Sem comparação no TQS:** sapata e bloco acima de C40 (nenhuma obra-padrão tem). Ali vale a norma, com conta à mão no teste.
- **Recalcular:** sapatas acima de C40. Em vigas e lajes o efeito é de centésimos.
- Testes: `tests/test_coeficientes_pela_classe_vi11g8.py`.
