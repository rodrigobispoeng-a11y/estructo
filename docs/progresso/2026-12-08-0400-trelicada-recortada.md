## 08/12/2026 — TR.2: treliçada de contorno não retangular (D-1392)

- `estructo/lajes/recorte.py`: contorno ortogonal (junta até 3 cm), retângulos ao longo das vigotas, painel de cada
  retângulo (lados de apoio exigem viga), trechos das vigotas pelo contorno e trechos de apoio do negativo.
- `processamento._trelicada`: contorno não retangular entra pela recorte; cada retângulo dimensionado como laje
  retangular (`_trelicada_recortada`), negativo de borda por trecho de apoio.
- `esforcos.momentos`: só as linhas da grelha dentro do painel (o painel de um trecho lê só as dele).
- `painel.retangular`; `_vizinha` não conta a treliçada recortada (D-1392 item 5); `Painel.lx_fixo`.
- `trelicada.dimensionar(negativos_de_borda=False)`.
- Correção do #1118: o ferro de uma barra vira ponto só na planta de lajes (`laje_desenho._faixa_de_uma_barra_no_ponto`);
  `faixa_de` volta a recusar e o editor recusa a faixa curta demais (test_revisao_editor_27_11).
- Censo nas obras reais: OBRA-3 18 → 21 de 22, OBRA-10 3 → 8 de 11, OBRA-12 12 → 16, OBRA-11 3 → 4, OBRA-9 5 → 6;
  OBRA-2 igual (13). Total das treliçadas em pavimentos com grelha: 54 → 68 de 77.
- Testes: tests/test_trelicada_recortada_tr2.py (7, oráculos à mão).
- D-1393: apoio da vigota de 10 cm em cada viga (critério `lajes_trelicada_apoio_vigota`), como o TQS (OBRA-3 Cobertura: TREFER.LST = vão livre + 20).
- Pendências: TR.2b chanfros (OBRA-10 L101/L205/L305), TR.3 grelhas que não montam, TR.6 positivo acima do TQS.
