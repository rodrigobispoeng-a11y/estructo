## 14/12/2026 — VI.11c combinações como o TQS (D-2235, D-2236)

- `tqs/carrpor.py`: `ler_coeficientes` e `criterios_do_carrpor` (ψ0/ψ1/ψ2 da acidental e γg favorável = γf quando o
  TQS não considera o favorável); a importação de pasta do TQS traz esses critérios no edifício (D-2235).
- Critério novo `combinacoes_variaveis_sempre` (padrão sim, como o TQS): a variável principal sempre com as outras
  variáveis × ψ0; «não» volta às combinações sem as variáveis secundárias (D-2236). Vigas, pilares e estabilidade.
- Obra-padrão, placar 4b: 1904 → 2176 itens dentro; reações das vigas 39 → 97 de 268.
- Teste: `tests/test_combinacoes_como_tqs_d2235_d2236.py`.
