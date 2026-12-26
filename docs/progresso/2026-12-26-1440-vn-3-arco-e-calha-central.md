## 26/12/2026 — VN.3, telhado em arco e duas águas com calha central

- Dois tipos novos na calculadora de vento. O arco usa os coeficientes da AS.4p, sem alterá-los; a calha central usa a Tabela 9 da NBR 6123:2023, com platibanda.
- Hipóteses na D-4010. Onde a Tabela 9 não cobre, a ferramenta avisa ou recusa.
- Testes: `tests/test_calculadora_vento_vn1.py`, com as contas à mão.
- A revisão achou no edifício metálico a leitura do h/b do arco abatido mais curto que o vão; a correção entrou na MET.21n (#2662).

VALIDADO por Eng. Rodrigo em 26/12/2026: telas aprovadas.
