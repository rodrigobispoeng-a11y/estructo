## 26/12/2026 — VN.3, telhado em arco e duas águas com calha central

- Dois tipos novos na calculadora de vento. O arco usa os coeficientes da AS.4p, sem alterá-los; a calha central usa a Tabela 9 da NBR 6123:2023, com platibanda.
- Hipóteses na D-4010. Onde a Tabela 9 não cobre, a ferramenta avisa ou recusa.
- Testes: `tests/test_calculadora_vento_vn1.py`, com as contas à mão.
- Correção no edifício metálico, achada na revisão: no arco abatido (flecha menor que 1/10 do vão) mais curto que o vão, o telhado plano da D-3980 era lido com a altura
  dividida pelo vão, e a Tabela 7 pede o menor lado da planta. A sucção a sotavento sobe. Processar de novo só quem tem esse caso.

AGUARDA VALIDAÇÃO: ok visual do Eng. Rodrigo.
