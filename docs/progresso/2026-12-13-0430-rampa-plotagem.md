## 13/12/2026 — Rampa na planta: linha de interrupção à meia altura e hachura laranja

Pedido do Eng. Rodrigo (12/12/2026 23h47 Cuiabá, thread ESTILO DE PLOTAGEM): a rampa aparece na planta com uma linha de
interrupção à metade da altura e com hachura laranja com 60 % de transparência.

- Rampa = laje cujas bordas seguem pelo menos duas vigas inclinadas (`Viga.dfs_fim`, as VR do TQS), o mesmo critério da
  D-2019 no pórtico (`planta.rampa_da_laje`).
- A linha de interrupção passa onde as vigas chegam à média entre o desnível mais alto e o mais baixo, com um
  zigue-zague (no meio, ou a um quarto da linha se cairia sobre o título da laje) e 15 cm de sobra de cada lado.
- Hachura na metade do lado do nível da planta (|dfs| menor), até as faces das vigas, como o desnível (D-1620); a
  outra metade é do pavimento vizinho (hipótese, a confirmar com o Eng. Rodrigo).
- Partes novas do esquema: `Laje.rampa` (hachura ACI 30, 60 %, sólida, nos três estados) e `Laje.rampa_interrupcao`
  (linha; 7 no modelador e na verificação, 3 nas fôrmas). Item «Rampas hachuradas» nos parâmetros de visualização.
- Laranja também no Ctrl+P (a pena impressa do nível 30 é preta), no DXF (camada LAJE-RAMPA com 60 % de
  transparência) e no PDF da folha (#FF8000 clareado a 60 %).
- Teste: `tests/test_rampa_plotagem_13_12.py`. Capturas em /mnt/project-files/estructo/estilo-plotagem/rampa-*.png.

Ajuste (13/12/2026 00h01 Cuiabá, Rodrigo): zigue-zague sempre no meio da linha (sem desvio do título), 3× maior
(`ZIGUE_INTERRUPCAO` 0,36 × 0,30 m), e a hachura contorna a interrupção (a laje é cortada pelo próprio traçado).
