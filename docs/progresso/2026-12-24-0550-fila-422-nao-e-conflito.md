## 24/12/2026 — Fila: 422 do update-branch só vira conflito se o ramo não mudou

- `tools/ci/fila.py`: quando o update-branch responde 422, a fila relê o PR. Se o head já mudou (outra volta da fila ou
  um push da frente trouxe a main), ou se o GitHub diz que o PR mescla, não põe `fila-conflito`; o PR fica para a
  próxima volta.
- Motivo: às 05h40 UTC a fila trouxe a main para o #2135 e a volta seguinte, ainda com o head velho, recebeu 422
  (`expected_head_sha` antigo) e pôs `fila-conflito` sem conflito nenhum.
- Testes: `tests/test_fila_ci.py` (422 com o ramo já mudado, 422 com o PR mesclável); o teste do conflito de verdade
  continua passando.
