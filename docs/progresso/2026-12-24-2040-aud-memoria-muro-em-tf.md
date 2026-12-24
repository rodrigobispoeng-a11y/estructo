## 24/12/2026 — AUD: contas da memória dos muros e das cortinas inteiras em tf

- Erro (só de texto): o motor escreve a unidade no fim da conta e `memoria_muro.texto_pt` só passava a tf o número junto da
  unidade. Saía «Md = γn·M = 1,00·12,45 = 1,27 tf·m/m» e «V − q·(Ø/2 + d/2) = 134,66 − 107,73·(…) = 10,80 tf»; em
  «VSd = a ≤ VRd3 = b e VRd2 = c tf», só c era convertido, com VSd e VRd3 em kN ao lado.
- Agora os termos de força, momento e pressão da conta (`_CONTAS`) vão a tf junto do resultado, e kN/m³, kN·m² e as unidades
  por estaca também. O cálculo, a prancha e a janela não mudam.
- Conferido contra os textos que o próprio motor escreve em tf (`motor.unidades`), em seis muros (direto, sobre estacas com
  quatro alturas de base, com dente) e na cortina CE1.
- Recalcular: nada. Reemitir as memórias de muros e de cortinas já entregues.
