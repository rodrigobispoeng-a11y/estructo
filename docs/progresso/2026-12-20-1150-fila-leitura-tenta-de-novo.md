## 20/12/2026 — Fila: leitura da API tenta de novo em falha passageira do GitHub

- `tools/ci/fila.py`: `Api._req` repete a leitura (GET) até 4 vezes, com 5, 10 e 15 s de pausa, quando o GitHub
  responde 5xx ou a conexão cai. Escrita (merge, rótulo, comentário) continua com uma tentativa só, para nunca repetir.
- Motivo: às 11h04 UTC o lote #1851/#1852 ficou verde, mas o `GET /pulls` da fila recebeu 503 e o job caiu antes de
  mesclar; o lote foi montado e testado de novo (~20 min perdidos).
- Testes: `tests/test_fila_ci.py` (503 seguido de resposta, desistência depois das tentativas, 4xx sem repetir,
  escrita sem repetir).
