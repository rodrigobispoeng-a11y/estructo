## 14/11/2026 — P.9a Inventário dos memoriais dos apps

- `docs/desenho/REFERENCIA-MEMORIAIS.md`: o memorial de cada app da família lido nos repositórios, só para leitura e
  sem copiar código. São eles SapataCalc (sapatas e alavanca), FundaCalc (estacas e blocos), CalcPunc, MuroCalc,
  FNSvigas e Nokkentved. O documento traz:
  - as seções, o grau de detalhe, as unidades e a aderência ao `PADRAO-MEMORIAL-PDF` de cada um;
  - o que é resumo e o que é passo a passo;
  - as diferenças a resolver: unidades kN×tf, palavras da situação, ordem das seções, hipóteses conservadoras e
    revisão ligada à emissão;
  - o que os motores do Estructo já entregam.
- Proposta para o P.9b: um tipo `Memoria` no domínio, com seções e blocos tipados como os do MuroCalc, mais o bloco
  `verificacao`. O resumido junta só as verificações; o detalhado junta tudo.

Sem código e sem teste (item só de documento).
Pendência: o formato final do memorial resumido espera o modelo do Eng. Rodrigo (D-267).
