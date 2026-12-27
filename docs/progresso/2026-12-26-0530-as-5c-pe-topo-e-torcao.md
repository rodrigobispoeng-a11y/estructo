## 26/12/2026 — AS.5c: pé, topo e torção da escada metálica

- `estructo/aco/pe_topo_escada.py`: placa do pé e ligação do topo com as forças do pórtico.
- Relatório «Perfis de aço»: grupo novo «Pé e topo de escada».
- Corrigido: a solda da chapa do topo na viga não era criada no modelo (AS.5). Escada já lançada recebe a solda ao aplicar a macro de novo.
- A força no corrimão entra no pé e no topo. A torção da viga de apoio sai com aviso, sem conta.
- Painel do guarda-corpo: «O piso segura a viga», desligado de partida.

- Terceira rodada da revisão: reprovado porque a torção da longarina no patamar contava um montante por vão. Agora conta todos, na pior posição, com teste
  por viga contínua. Também voltou ao teste a conferência do pé e do topo; na escada de 10 m do teste a chapa do topo não atende (117 %).

- Quarta rodada, com conta à mão de cada função: reprovado pela viga em balanço, conferida como biapoiada, e pela força do corrimão dentro da escada. As duas saíram e
  viraram aviso na Central. Corrigidos o balanço da placa do pé no lado aberto do U e a posição dos montantes na torção da viga I.
- Quinta rodada: contas aprovadas à mão; reprovado porque o balanço com viga de borda e as barras emendadas passavam sem aviso. Agora avisam.

- Sexta rodada, autorizada pelo Eng. Rodrigo em 26/12/2026: pé, topo e alma do apoio em ordem. Reprovou só a torção da viga I (pilar que nasce sobre a viga e força axial).
  Como ficou combinado no pedido da revisão, essa conta saiu e virou aviso.

Pendências: fila AS.5e.
