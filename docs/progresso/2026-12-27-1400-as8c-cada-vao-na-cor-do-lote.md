## 27/12/2026 — AS.8c Cada vão da viga na cor do lote dele

Continuação da AS.8b. Antes, a viga com vãos em lotes diferentes ficava inteira em magenta (D-3643).

- 3D do edifício: cada vão da viga e cada lance do pilar na cor do lote ou da fase dele, com a troca no apoio, também com as chapas e os parafusos ligados. Desligar um
  lote na legenda apaga só os vãos dele.
- Vista de trabalho do aço: a barra troca de cor no apoio, no eixo e no corpo.
- Planta: a viga também aparece em duas cores.
- A legenda conta cada vão no lote dele.
- No mapa por lote, a chapa fica na cor da peça em que é soldada (D-3644). Antes ela ficava no laranja do layer, igual à cor do segundo lote.
- Revisão independente: numa torre com 1.150 vãos, a pintura a cada comando caiu de 0,51 para 0,03 s, porque usa os sólidos que o 3D já tem e serve a todas as vistas. O
  pedaço curto da viga de eixo quebrado deixou de sair preto na vista de trabalho. A emenda do pilar vem da regra da fabricação, e a cor acompanha a mudança de nível.
- As chapas das duas peças que se encontram na emenda do pilar ficam no mesmo lance e têm a cor dele (D-3644).
- Conferência: `tests/test_vaos_por_lote_as8c.py`, com a divisão dos vãos igual à da janela «Listas e lotes». Capturas: `tools/bench/capturar_as8c.py`.

Telas aprovadas pelo Eng. Rodrigo em 27/12/2026, 14h07 UTC (PR #2830).
