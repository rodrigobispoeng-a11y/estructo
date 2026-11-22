## 22/11/2026 14h30 UTC — Vento: «Calcular Ca» nos dados do edifício (D-472)

- `estructo/cargas/arrasto.py`: ℓ1, ℓ2 e h por caso de vento e Ca pelas Figuras 4 e 5 da NBR 6123:2023 (6.1.2),
  interpolação bilinear em log10 sobre a grade digitalizada `estructo/normas/dados/ca-nbr6123-2023.json`.
- `Vento.turbulencia` («baixa» padrão, «alta»), com validação e gravação no arquivo.
- Aba Vento: botão «Calcular Ca» preenche a coluna Ca de cada caso; nota com ℓ1, ℓ2 e h (h/ℓ1 e ℓ1/ℓ2 na dica);
  combo de turbulência; coluna da direita em rolagem para caber em janelas baixas.
- `tools/digitalizacao_ca/`: scripts da digitalização (as imagens das figuras ficam fora do repositório).
- Testes: `tests/test_vento_arrasto.py` (dimensões, cota inicial, pontos lidos das figuras ±0,03, bordas, botão).
- Captura: `docs/capturas/vento-calcular-ca.png` (edifício-exemplo de 16/11: 0°/180° Ca = 1,18; 90°/270° Ca = 1,25).

Pendências: validação do Eng. Rodrigo (D-472: tolerância, digitalização, cota inicial padrão, comparação com o TQS).
