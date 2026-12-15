## 15/12/2026 — RR.16 pórtico das mesas guardado no processo

Frente RR (thread «Cortar o tempo do processamento global»).

- Cada tarefa dos processos de trabalho do global (uma grelha da transferência, as vigas de uma planta) abre o seu
  bloco de `grelha.mesas_guardadas()` e gerava o pórtico das mesas inteiro de novo, com as molas da laje dos pilares
  que nascem nela (e, dentro de cada mola, outra grelha com outro pórtico das mesas). Na OBRA-7: 27 grelhas, ~20 s cada.
- Agora `grelha._portico_das_mesas` guarda o pórtico no processo pelo conteúdo do modelo (`_MESAS_DO_PROCESSO`, no
  máximo 2): hash do projeto e do edifício com o id de cada critério em branco (as tarefas montam o projeto do cálculo
  com critérios novos, de id sorteado, que o cálculo não lê) e o estado das molas (`mola_laje.calculando`).
- OBRA-7 a frio (nuvem, 3 processos, sem pilares nem fundações): 923 → 633 s (pórtico pronto em 584 → 377 s), vigas
  `7b301c964305` e documentos `9143ba07197b` iguais. Uma tarefa de grelha: 19 → 3,5 s.
- Testes: `tests/test_mesas_do_processo_rr16.py` (o 2º bloco não gera de novo, grelha igual à do zero, modelo e
  critério diferentes geram, critérios iguais com outro id reaproveitam, limite de 2).
