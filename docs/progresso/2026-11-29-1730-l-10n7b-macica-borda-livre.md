## 29/11/2026 — L.10n7b: laje maciça com borda livre (20.2)

O que mudou:
- `lajes/processamento.py` e `lajes/painel.py` (já com a opção da D-504): a maciça aceita lado sem viga como borda
  livre; `lajes/dimensionamento.py` não arma negativo de borda nela.
- `lajes/armacao.armar_borda_livre`: U (grampo) com a bitola e o s do positivo perpendicular, abas ≥ 2h e ≥ ℓb, e as 2
  barras de canto (`PAPEL_BORDA_LIVRE`, agora em `armacao`, a nervurada usa o mesmo).
- Desenho: o U curto na planta sem as medidas e com a chamada fora da laje (`Ferro.medidas_na_planta`); o detalhe típico
  «BORDA LIVRE» desenha a aba de cima do grampo com o comprimento dela e a cota.
- Hipóteses na D-507.

Testes: `tests/test_laje_macica_borda_livre.py` (oráculo à mão: perna, abas, ℓb, quantidade, barras de canto; desenho).

Pendências: ok visual do Eng. Rodrigo (capturas em fatia-laje/macica-borda-livre/); a planta positiva desse caso tem
sobreposições do arranjo por faixas (código anterior), anotadas para a L.7c.
