## 23/12/2026 — VI.11d3c17 Ecs no deslocamento do vento em serviço

- Decisão do Eng. Rodrigo (D-2603): `els_fator_modulo` 1,1 → 1,0. O deslocamento do vento cresce 10 % nos edifícios do escritório;
  esforços, γz, armaduras e flechas não mudam.
- A importação do TQS e os dez geradores de modelos de validação gravam 1,1 no edifício, e a comparação com o PORALF fica como estava.
- Edifício já salvo guarda o valor de quando foi criado: conferir os criados com a versão do #2014 (têm 1,1).
- Revisão independente: aprovado; corrigidos o texto dos edifícios salvos, a origem do critério e o `tools/importar_ldf.py`.
- Testes: `tests/test_servico_modulo_tqs_d2603.py` (padrão, importado e modelo de validação); os oráculos não mudaram.
