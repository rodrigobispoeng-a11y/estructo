## 22/12/2026 — Fila: dispara o workflow do núcleo Rust depois de mesclar

- Achado na medição do visualizador no notebook (thread «Acelerar o visualizador de esforços (3)»): o ambiente do app
  estava com o núcleo de antes do VE.19 (árvore 38b277b8; main 3a7c0e55) e a troca de combinação rodava pela reserva
  em numpy. A versão «nucleo-windows» do GitHub era de 20/12 06h51 UTC: a roda nova só saía pelo agendamento
  (`cron` a cada 30 min), que o GitHub atrasou por horas (rodadas em 21/12 às 02h19, 09h46 e 19h34 UTC, nenhuma depois
  do VE.19), e a mescla da fila, feita pelo GITHUB_TOKEN, não dispara o `push`.
- O que mudou: `tools/ci/fila.py` dispara `nucleo-rust.yml` na main junto com os lentos, depois de cada mescla (o job
  `precisa` só compila se a árvore de nucleo/ mudou); `tests/test_fila_ci.py` confere o disparo. Disparado à mão em
  22/12 para publicar a roda da main atual.
- Pendências: o atalho atualiza o núcleo quando a pasta local estiver numa main com a roda publicada.
