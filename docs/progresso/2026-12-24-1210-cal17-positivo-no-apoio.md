## 24/12/2026 — CAL.17: positivo contínuo sobre o apoio com momento positivo (D-2704)

- Causa: o positivo cortado parava 10φ além da face do apoio mesmo com o pico do momento em cima dele (pilar que nasce em viga, viga de apoio
  flexível), e a conferência contava a barra inteira e não acusava.
- TQS (`VIGAS.REP`, seis edifícios): em 92 de 95 faces com momento positivo no apoio interno chega a As inteira do vão.
- Mudou no detalhe: as barras de baixo dos dois vãos viram uma só (até 12 m) ou se emendam sobre o eixo; a que sobra de um lado vai até onde as
  outras bastam, mais ℓb. Critério `vigas_positivo_continuo_no_apoio` (sim). Momento até 0,1 kN·m no apoio conta como resíduo.
- Mudou na conferência: junto desses apoios a barra de baixo conta pela fração ancorada, e o reforço cobre o que faltar.
- Desenho: a linha da cota da ponta solta não cai mais em cima da linha de outra barra, se houver outro lugar.
- Medido (mesmo dimensionamento, aço de todas as vigas; menor MRd/Md junto do apoio):

| Edifício | Antes (kg) | Agora (kg) | Vigas que mudam | Exemplo, MRd/Md |
|---|---|---|---|---|
| Extremos | 3 154,7 | 3 152,9 | 2 | V5 do Piso 2: 0,51 → 1,03 |
| Obra-padrão de transição | 6 596,5 | 6 602,2 | 2 | V1 do Piso 2: 0,00 → 1,49 |
| OBRA-2 | 7 172,8 | 7 172,8 | 5 | V143: 0,54 → 1,07 |
| OBRA-3 | 3 161,8 | 3 162,9 | 4 | V119: 5,26 → 8,12 |

- Seguem abaixo de 1, com aviso, antes e agora: V149 da OBRA-2 (o momento do balanço não cabe na seção) e V902 da OBRA-3 (D-2705).
- A V130 da OBRA-2 dá erro no detalhe («as barras devem ficar dentro da seção»), com o critério ligado ou desligado; não foi tratada aqui.
- Testes: `tests/test_positivo_no_apoio_cal17_d2704.py` (19, contas à mão e viga elástica por superposição).
- Revisão independente: a 1ª rodada reprovou (vãos perto de 12 m ficavam com menos aço no apoio; no degrau do fundo a barra saía do concreto).
  Corrigido, com teste dos dois casos. A 2ª aprovou; as ressalvas leves (alcance da conferência e avisos) foram corrigidas depois dela, e o
  que já existia antes foi para a D-2705.
- Captura: `docs/capturas/cal17-positivo-no-apoio.png` (edifício de ensaio).
- Aprovação visual: o Eng. Rodrigo aprovou em 24/12/2026 (13h30 UTC) as seis capturas de antes e depois.
