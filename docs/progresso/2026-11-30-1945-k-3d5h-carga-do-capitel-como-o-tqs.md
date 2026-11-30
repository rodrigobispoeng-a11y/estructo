## 30/11/2026 — K.3d5h: carga em volta do capitel como o TQS, só para validar (D-1076)

Frente de validação (R4 da ponte, CT-D4 parte 2), sequência do #869.

- A FZ baixa dos pilares internos do Piso 2 não é rigidez (vigas, nervuras, torções e plastificações mexem até 3 kN).
  É a carga: o TQS reparte as cargas de área pela largura das seções, que em volta do capitel se sobrepõem, e põe 35 a
  45 % a mais de G na região maciça. O Eng. Rodrigo confirmou que é um erro conhecido do TQS.
- Decisão (Eng. Rodrigo, «Copiar o TQS por critério»): critério `grelha_carga_capitel_tqs`, 0 no projeto, 1 nas
  rodadas de validação (`analitico/cargas.py`, `_fatores_do_capitel_tqs`).
- Com o critério: G do P7/P8/P9 72,5/66,6/69,2 kN (TQS 75,4/63,8/70,9; antes 64,3/59,4/61,2). PP sem mudança.
- Tentativa descartada: as «divisões adicionais» do capitel (PR #872 antigo) só pareciam ajudar por um erro de largura
  tributária; com a largura certa não mudam a FZ.
- Teste: `test_carga_em_volta_do_capitel_como_o_tqs` (oráculo à mão pela fôrma ATEX 61/21 do L.10n4).

Pendências: K.3d5i (bordas e cantos do Piso 2), rodada R4 da ponte com o critério ligado.
