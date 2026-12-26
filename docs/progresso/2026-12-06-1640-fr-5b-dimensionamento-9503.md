## 06/12/2026 — FR.5b: regras do 9503 no dimensionamento das lajes (garagem, pilar, positivo 16–20; D-1169)

- `dimensionamento.escolher`: menor bitola do positivo (`ParametrosLaje.bitola_minima_positivo`) e positivo restrito a
  (s_min, s_max) (`positivo_espacamento`), com volta à regra geral e aviso quando não cabe.
- `processamento.parametros`: garagem (`area_de_veiculos`: pavimento Garagem/Subsolo ou edifício de garagem) liga a
  mínima `lajes_garagem_bitola_minima` (6,3, ligado); `lajes_positivo_espacamento_franca` (desligado) liga 16–20.
- `lisa.faixas_sobre_pilares(bitola_minima=)`: `lajes_negativo_pilar_bitola_minima` (8, ligado).
- Padrões pelo cartão do Eng. Rodrigo (D-1169). Chamada das faixas estreitas: sem lugar livre, aceita o que cruza menos
  linhas (no Piso 1 do edifício de teste uma passou a cruzar 4 com o ø8).
- Testes: tests/test_lajes_regras_9503_fr5b.py (oráculos de s à mão). Capturas em docs/capturas/FR.5b-*.png.
- Pendências: FR.5c (malha dupla da casa de máquinas e volvente junto a cortina); «ø8 mesmo em borda» na calibração.
