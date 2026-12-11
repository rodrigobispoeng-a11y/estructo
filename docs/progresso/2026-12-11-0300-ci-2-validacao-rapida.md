## 11/12/2026 — CI.2: validação do projeto 4× mais rápida e lista completa para a tela

Continuação do CI.1 (PR #1339). Só tempo: nenhum resultado muda.

O que mudou:
- `modelo.validar`: nomes repetidos e IDs repetidos por contagem única (`_Contagem`, `Counter`), no lugar de
  `list.count` dentro do laço (O(n²)); cargas pontuais do pavimento leem os contornos dos pilares uma vez
  (`cargas.posicao.ContornosDosPilares`, que repete a mesma sequência e o mesmo erro no mesmo ponto); em
  `validar_relacoes`, cada polígono passa por `problemas_poligono` uma vez.
- `validar(..., marcas_documentos=)` + `modelo.com_documentos`: a lista sem os documentos ganha os problemas deles no
  lugar e na ordem de `validar(projeto)`.
- `Historico.problemas(memo_documentos)`: a lista completa do estado atual, tirada da validação do último comando,
  quando ela ainda vale; None manda a tela validar. Para `atualizar_estado_do_projeto` (thread da interface).
- `_retrato(projeto, documentos=False)` não desce nos objetos de dentro dos documentos quando a validação guardada não
  os conferiu (0,08 → 0,02 s no OBRA-7).

Medido (nuvem, OBRA-7): `validar(projeto, False)` 1,48 → 0,39 s; mover pilar/viga ~1,0 → ~0,46 s; os 33 comandos
107 s (main) → 21 s; obra treliçada 83 → 19 s.

Igualdade: `validar` com e sem documentos, `posicao_das_rpus` e `com_documentos(validar(sem), marcas) == validar(com)`
nas 10 obras da nuvem; as sequências de comandos com recusas iguais à main na OBRA-7, na OBRA-1 e numa obra treliçada do material privado.
