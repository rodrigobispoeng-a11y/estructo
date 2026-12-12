## 11/12/2026 — PG.R3 Resultantes do ELU dos pilares no núcleo Rust (ADR-0017)

Continuação do PG.R2 (cartão de 11/12/2026, 18h57 UTC): depois da seção, o maior resto dos pilares era o ELU
(`resultantes_varios` das amostras de cada direção e `resultantes` plano a plano, ~17 %).

- `SecaoNucleo.resultantes` = `_resultantes_inclinado` (grau 1, sem a tangente) e `SecaoNucleo.resultantes_varios` =
  `integracao.resultantes_varios` (os planos que o Python faz juntos; os de lado paralelo à linha neutra e os uniformes
  voltam ao Python). A hipotenusa em vetor chama o laço do `np.hypot` sobre os mesmos vetores; com um só plano, a
  escalar, como o Python.
- Conferido antes: a soma em eixos (1, 2, 3) e em eixo 1 do numpy é, por plano, a mesma soma par a par do bloco.
- `tests/test_nucleo_secao.py::test_resultantes_iguais_bit_a_bit` (>1.000 planos, lotes de vários tamanhos).

Medida (nuvem, 1 processo, OBRA-3 P9/P13/P21, main de 11/12 ~20h UTC com o #1431, que mudou os pilares):
reserva em Python 1.137,7 s; PG.R2 281,7 s; PG.R2 + PG.R3 223,7 s (5,1× no total); sha cc7d69470967 nos três.
