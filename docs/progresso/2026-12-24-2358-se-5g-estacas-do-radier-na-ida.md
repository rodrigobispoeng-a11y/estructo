## 24/12/2026 — SE.5g: as estacas do radier vão ao TQS pela ponte

- **Ida:** o pacote e o roteiro levam posição, diâmetro, comprimento, altura dentro da laje e molas de cada estaca, digitadas ou pela sondagem.
- **Montagem:** o pacote Python do TQS não cria a estaca; ela é inserida pelos comandos do Modelador, em segundo plano, com a contagem conferida
  antes de salvar. Se a inserção falha, o edifício não é processado.
- **Depois de processar:** a grelha é lida e sai aviso da estaca sem mola ou em cima de um cruzamento da malha, que o TQS ignora (D-2819).
- **Comparado no TQS:** grelha e reações iguais às do edifício com as estacas inseridas à mão.
- **Testes:** `tests/test_tqs_ponte_estacas_radier_se5g.py`. Dúvida: D-2853.
