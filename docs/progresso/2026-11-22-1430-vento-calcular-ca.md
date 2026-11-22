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

### 22/11/2026 14h50 UTC — precisão das curvas (pedido do Eng. Rodrigo)

- Eixos calibrados por trechos entre linhas de grade (antes, reta única com resíduo de até 0,007 em log10) e grade 4×
  mais fina (passo ~0,0063). Erro nos pontos das curvas: 0,022 → 0,007 (Figura 4) e 0,031 → 0,010 (Figura 5).
- As figuras no PDF são imagens (~160 a 200 ppi), não vetores: 1 pixel da origem ≈ 0,005 a 0,01 em Ca.
- Tolerância dos testes de ±0,03 para ±0,015, aprovada pelo Eng. Rodrigo (22/11 14h43 UTC).
- Curvas aprovadas pelo Eng. Rodrigo; teste novo contra dois Ca do TQS (1,26 e 1,31; Estructo 1,261 e 1,307).
