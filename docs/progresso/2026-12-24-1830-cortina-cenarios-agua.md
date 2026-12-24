## 24/12/2026 — Revisão do código (cortinas): os dois cenários de água nas fases com laje ou tirante

Com nível d'água no lado contido e o lado escavado sem nível (ou com nível abaixo do fundo), a cortina é calculada em dois
cenários: água no fundo da escavação e lado escavado seco. No balanço, a envoltória dos dois já valia. Nas fases com laje,
estronca ou tirante, `apoios.analise_fase` ficava só com o cenário de maior momento e tirava dele também o cortante, as
reações, a segurança do passivo e o deslocamento. Um cenário sem equilíbrio era descartado em silêncio.

Exemplos com a cortina do caso MOOV (H = 6 m, D = 50 cm, s = 0,80 m) e água no terreno:

- lajes a 0, 3 e 6 m, φ' = 28° abaixo de 2,4 m, água a 3 m, pé a 9 m: a segurança do passivo saía 1,64 (atende 1,5); com água
  no fundo ela é 1,06 (não atende);
- lajes a 0 e 3 m, φ' = 32°, água a 1 m, pé a 9 m: com água no fundo não há equilíbrio; a fase saía calculada pelo lado seco.

Agora cada resultado é o pior dos dois: momento, cortante, reação de cada apoio, segurança do passivo, deslocamento e momento
de serviço. Se um cenário não tem equilíbrio, a fase não atende e a memória diz qual. A busca da ficha já conferia os dois.

Testes: `tests/cortina_motor/test_cortina_motor_cenarios_agua_apoios.py` (cada cenário rodado sozinho é o oráculo). Os demais
testes de cortina passam sem mudança. Sem água no lado contido nada muda.
