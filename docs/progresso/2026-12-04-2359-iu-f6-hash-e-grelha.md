## 04/12/2026 — IU.F6 hash do modelo sem a documentação e grelha em segundo plano

Interface fluida (pedido do Eng. Rodrigo, 04/12/2026 18h22 Cuiabá). A vigia (IU.F3) mostrou que Análise › Deformada
prendia a interface por 10,9 s no edifício do Rodrigo, quase tudo em `revisoes.calcular_hash`, chamado duas vezes por
`grelha.gerar`.

- `calcular_hash` já não converte em dicionário os campos de `FORA_DA_ASSINATURA` (documentos, folhas, desenhos),
  que saíam do hash depois de convertidos. O conteúdo montado agora é mudado no lugar, sem a cópia profunda.
  - O hash é idêntico: c742…b1f7 no arquivo do Rodrigo, antes e depois. O teste compara com o caminho antigo
    escrito por extenso.
  - Tempo de uma chamada: 0,75 s → 0,006 s.
- O visualizador da grelha (Deformada, Diagramas na grelha) resolve a grelha em segundo plano, com a janela de
  andamento.
- Deformada: 10,9 s → 2,0 s, dos quais 1,3 s em segundo plano.
- Teste: `tests/test_hash_rapido_04_12.py`. 451 testes de grelha, revisões, hash e procedência passam.
