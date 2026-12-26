## 28/11/2026 — L.6g: flechas das vigas numa grelha não linear só por pavimento

`vigas.processamento.flechas_do_pavimento` e critério `grelha_nl_escopo` (padrão «Uma grelha por pavimento», D-825):
uma resolução com o aço real de todas as vigas; o global manda uma tarefa por pavimento (`flechas_em_paralelo(...,
projeto=projeto)`). Contagem de critérios 255. Testes: uma chamada por pavimento e flecha igual à da grelha com a
união das armaduras; a opção por viga continua. Pendência: aço real das lajes nessa grelha (lajes processadas antes
das flechas das vigas).
