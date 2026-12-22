## 22/12/2026 — VI.11b2c2

- 1º placar da versão de 19 tipos com as RPUs no TQS (código sem a D-2535): equilíbrio 100 %, γz 100 %, esforços 87 %, aço
  86 %, reações 70 % na meta. As reações fora eram quase todas da V2, 12 a 44 % abaixo.
- Causa (D-2536): na planta maciça o TQS também não cria nó da malha a até 5 cm da face na linha que só chega ao pilar.
  Critério `grelha_cruzamento_junto_face_linha_que_chega`, padrão 1. V2 no P10, peso próprio: 5,10 → 7,38 tf × 7,23.
- Regra conferida em 13 edifícios processados no TQS com `tools/bench/cruzamentos_linha_que_chega.py`, sem exceção.
- Testes: o novo e 297 arquivos de grelha, lajes e critérios. A suíte completa fica com a fila.
- Pendências: repetir os placares de 19 tipos e da curta com a D-2535 e a D-2536; momentos menores de P5 a P8; aço do P1 e
  do P12 (três lances 38 a 42 % acima).
