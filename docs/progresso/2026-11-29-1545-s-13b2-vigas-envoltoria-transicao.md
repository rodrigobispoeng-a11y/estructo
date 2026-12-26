## 29/11/2026 — S.13b2: vigas pela envoltória do pórtico elástico e do enrijecido (D-996)

- **O que mudou:** `vigas.processamento.esforco_do_portico` junta os diagramas do pórtico enrijecido, com o nome
  «(transição enrijecida)», aos do elástico, quando o edifício tem pilar que nasce em viga. A viga dimensiona pela
  envoltória dos dois pórticos e da grelha, como o TQS.
- **FRONTEIRA, V2:** no Piso 1, Md+ 92,3 kN·m no elástico e 236,0 no enrijecido. No Piso 2, 83,3 e 40,8.
- **Testes:** `tests/test_pilar_nascendo_carga.py::test_viga_de_transicao_pela_envoltoria_dos_dois_porticos` e os
  testes vizinhos de vigas e do global.
- **Pendência:** S.13c, a carga na grelha pela N do pórtico enrijecido.
