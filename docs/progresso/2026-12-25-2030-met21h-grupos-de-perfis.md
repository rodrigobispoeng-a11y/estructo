## 25/12/2026 — MET.21h: grupos de perfis que dividem as mesmas propriedades

- Pedido do Eng. Rodrigo, com o CYPE 3D como referência: Modelo › Aço › «Agrupar perfis» e «Desagrupar perfis». As peças do grupo têm o mesmo perfil, extremos,
  giro e função (no pilar, o perfil de cada lance, o vínculo e a base articulada); mudar numa peça muda em todas, com um Ctrl+Z só.
- Posição, nome e cargas continuam de cada peça. Ao agrupar valem as propriedades da peça de perfil mais pesado; o grupo é de um tipo só (barras, de uma função só).
- A lista de perfis (MET.21g) e «Otimizar perfis» tratam o grupo como uma peça: vale o pior aproveitamento dele. O painel Propriedades mostra o grupo.
- `agrupar_perfis` e `desagrupar_perfis` estão no catálogo do MCP. O nome do grupo fica fora das assinaturas: agrupar peças já iguais não desatualiza o cálculo.
- Teste: `tests/test_grupos_de_perfis_met21h.py`. Capturas `docs/capturas/MET.21h-*.png`, pelo `tools/bench/capturar_met21g.py`.
