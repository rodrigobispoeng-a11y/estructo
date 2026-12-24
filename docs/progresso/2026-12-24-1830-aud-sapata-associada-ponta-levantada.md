## 24/12/2026 — AUD: faixa transversal da sapata associada com a ponta levantada

Achado na leitura a fundo das sapatas (pedido do Eng. Rodrigo de 24/12).

- A faixa transversal sob cada pilar usava q = N/b + 12·N·e·t/b³ em qualquer excentricidade. Com e > b/6 isso punha
  o solo em tração numa ponta e dava pressão menor que a real na outra. Agora vale o triângulo de contato de
  comprimento 3·(b/2 − e) (`detalhamento.pressao_linear`), no momento da face e no tirante das bielas. Até b/6 nada muda.
- Com a resultante do pilar na borda ou fora da largura, a flexão da combinação reprova com o motivo.
- Quanto muda (balanço de 0,39·b, conta à mão): momento +4 % com e = b/4 e +19 % com e = b/3.

**Testes:** `tests/test_sapata_associada_ponta_levantada_aud.py` (oráculos à mão) e os testes de sapata.

**Recalcular:** sapatas associadas com a carga de um pilar a mais de 1/6 da largura do centro, na direção transversal.
