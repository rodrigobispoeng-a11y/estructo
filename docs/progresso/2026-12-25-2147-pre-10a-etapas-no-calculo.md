## 26/12/2026 — PRE.10a: as etapas de montagem entram no cálculo

- Cada etapa da tabela «Etapas de montagem» ganha o próprio pórtico, com as peças montadas, as ligações ainda soltas ou já solidárias, as cargas pedidas, as combinações e a 2ª ordem.
- Vigas, pilares, sapatas e blocos são dimensionados pela envoltória da estrutura acabada com as etapas, nunca pela soma. O memorial da viga diz qual etapa governou cada esforço e a combinação do pilar traz o nome da etapa.
- Critério novo: γf das combinações das etapas, 1,20 (D-3615).
- As ocorrências mostram o γz de cada etapa. A etapa que não fecha sai da envoltória e gera aviso grave; a estrutura acabada continua.
- Sem etapas, ou em edifício moldado no local, nada muda.
- Medida na nuvem (3 × 2 vãos, 4 pavimentos, duas etapas, 3 processos): de 30 s para 66 s e de 1,06 para 1,50 GB de pico somado. Roteiro em `tools/bench/etapas_pre_moldado.py`.
- Ficam para a PRE.10b: radier, brocas, tubulões, punção e flechas pela envoltória, e os resultados de cada etapa nas telas.
- Testes, com contas à mão, em `tests/test_etapas_no_calculo_pre10.py`.
