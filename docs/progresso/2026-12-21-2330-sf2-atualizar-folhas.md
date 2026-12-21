## 21/12/2026 — SF.2 «Atualizar folhas» na lista de emissão

- Item: SF.2 (fila do SF.1, `docs/roadmap/43-sf.md`).
- O que mudou: botão «Atualizar folhas» na lista de emissão (`JanelaListaEmissao.atualizar_folhas_desatualizadas`),
  ligado pela janela principal a `atualizar_folhas` (a mesma conta do «Atualizar folha» da folha aberta). Atualiza as
  desatualizadas escolhidas ou, sem escolha, todas; a cópia da lista recebe só os campos que a atualização mudou, então
  status, fase e numeração editados antes continuam e o OK não devolve a marca. As que esperam o global ficam citadas.
- Testes: 2 novos em `tests/test_folhas_desatualizadas_sf1.py` (todas sem escolha, sem perder a fase editada; só as
  escolhidas). Capturas: `tools/bench/capturar_sf2.py` (28 ms no edifício pequeno dos testes).
- Pendências: ok visual do Eng. Rodrigo; comando MCP com nome estável fica na fila (a conta usa a janela).
