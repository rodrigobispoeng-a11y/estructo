## 25/12/2026 — MET.21h: grupos de perfis que dividem as mesmas propriedades

- Pedido do Eng. Rodrigo, com o CYPE 3D como referência: Modelo › Aço › «Agrupar perfis» e «Desagrupar perfis». As peças do grupo têm o mesmo perfil, extremos,
  giro e função (no pilar, o perfil de cada lance, o vínculo e a base articulada); mudar numa peça muda em todas, com um Ctrl+Z só.
- Posição, nome e cargas continuam de cada peça. Ao agrupar valem as propriedades da peça de perfil mais pesado; o grupo é de um tipo só (barras, de uma função só).
- A lista de perfis (MET.21g) e «Otimizar perfis» tratam o grupo como uma peça: vale o pior aproveitamento dele. O painel Propriedades mostra o grupo.
- `agrupar_perfis` e `desagrupar_perfis` estão no catálogo do MCP. O nome do grupo fica fora das assinaturas do cálculo; o comando
  de agrupar, como qualquer edição da peça, ainda pede para processar de novo.
- Girar, espelhar ou inverter uma peça do grupo não muda as pontas nem o giro das outras; o pincel de propriedades não põe nem tira ninguém do grupo.
- Limite: o extremo ou o vínculo próprio de uma ocorrência do pavimento-tipo continua só dela.
- Teste: `tests/test_grupos_de_perfis_met21h.py`. Capturas `docs/capturas/MET.21h-*.png`, pelo `tools/bench/capturar_met21g.py`.
- Corrigido junto: o pincel de propriedades leva ao pilar o perfil de aço do lance (antes levava só b e h).
