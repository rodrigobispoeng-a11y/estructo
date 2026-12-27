## 27/12/2026 — CI: cada parte do pytest-linux em duas metades

- O que mudou: em `.github/workflows/testes.yml`, o passo «pytest (PR, sem os lentos)» roda a parte `p/8` como duas
  rodadas seguidas, `p/16` e `(p+8)/16`, cada uma com processos novos. Como `parte_do_teste` usa `crc32 % N`, os
  testes com resto `p-1` ou `p+7` por 16 são exatamente os de resto `p-1` por 8: a parte é a mesma, só dividida.
  O JUnit sai em `junit-pr-1.xml` e `junit-pr-2.xml` (o artefato pega `junit-pr-*.xml`; a fila lê a pasta inteira).
- Por quê: a parte 5 do #2632 caiu duas vezes com «shutdown signal» perto do fim, sem teste vermelho; a memória de
  cada processo cresce até ~4 GB ao longo da rodada. O mesmo já tinha travado partes de lotes em 26/12.
- Separado do #2632 (telhamento) para entrar sozinho e rápido: a fila não junta em lote PR que muda workflow.
- Pendências: nenhuma. Se ainda cair, dividir em três.
