## 28/11/2026 — L.6j: aço real das lajes na grelha das flechas das vigas

`vigas.processamento.armaduras_das_lajes` (D-827) no caminho serial e no paralelo (`flechas_em_paralelo` calcula no
processo principal e passa às tarefas). Testes de `test_flechas_grelha_nl.py` conferem a grelha com a união do aço
das vigas e das lajes.
