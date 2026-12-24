## 24/12/2026 — AUD (corrida sob pilar-parede)

- Leitura a fundo das fundações: `sapatas.processamento.cargas_por_metro` usava o trapézio q = N/ℓ·(1 + 6·e/ℓ) para qualquer
  excentricidade ao longo do pilar. Acima de ℓ/6 a ponta levanta e a borda recebe mais: com e = ℓ/3, 4·N/ℓ em vez de 3·N/ℓ (contra a
  segurança). Agora vale o triângulo de contato só de compressão.
- A combinação com o pilar tracionado era pulada em silêncio; agora a corrida é recusada com o motivo, como a que tem a resultante fora
  da base.
- Testes com oráculo à mão em `tests/test_sapata_corrida_modelo.py`; D-622 atualizada.
- Pendência: a área comprimida mínima de 2/3 (NBR 6122:2022, 7.6.2) não é conferida ao longo do comprimento; o peso da sapata e do
  reaterro continua fora dessa conta (a favor da segurança).
