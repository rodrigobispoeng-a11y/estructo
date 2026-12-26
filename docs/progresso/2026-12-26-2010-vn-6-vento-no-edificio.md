## 26/12/2026 — VN.6, a calculadora de vento e o edifício metálico aberto

- A calculadora abre com o telhado, os pórticos, as terças e o vento do edifício aberto. «Ler do edifício» traz de novo.
- «Levar ao edifício» mostra o que muda, de quanto para quanto, e grava V0, S1, categoria, S3, classe e pressão interna. As forças não vão prontas: o edifício as recalcula com a
  geometria dele.
- O campo S3 da calculadora passou a aceitar até 2,0, como a aba Vento do edifício.
- Código sem Qt: `estructo/aplicacoes/vento_do_edificio.py`. Testes: `tests/test_calculadora_vento_edificio_vn6.py`. Capturas: `tools/bench/capturar_vn6.py`.
- Hipóteses: D-4092. Como toda janela de configuração, a gravação não entra no Ctrl+Z (MOD-21).

Revisão independente (26/12/2026): reprovou a primeira versão, corrigida com teste. Uma leitura recusada deixava os valores padrão na tela e «Levar» os gravava; e os pilares
treliçados não entravam na distância entre pórticos.

Telas aprovadas pelo Eng. Rodrigo em 26/12/2026.
