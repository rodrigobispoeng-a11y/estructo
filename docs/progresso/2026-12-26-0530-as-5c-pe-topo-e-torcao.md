## 26/12/2026 — AS.5c: pé, topo e torção da escada metálica

- `estructo/aco/pe_topo_escada.py`: placa do pé e ligação do topo com as forças do pórtico; torção do guarda-corpo na viga I e nos degraus da escada.
- Relatório «Perfis de aço»: grupo novo «Pé e topo de escada»; as contas da torção entram na linha do guarda-corpo.
- Corrigido: a solda da chapa do topo na viga não era criada no modelo (AS.5). Escada já lançada recebe a solda ao aplicar a macro de novo.
- A força no corrimão entra na longarina, no pé e no topo. Revisão independente: a torção passou a ser conferida em todas as vigas de apoio.
- Painel do guarda-corpo: «O piso segura a viga», desligado de partida.

- Terceira rodada da revisão: reprovado porque a torção da longarina no patamar contava um montante por vão. Agora conta todos, na pior posição, com teste
  por viga contínua. Também voltou ao teste a conferência do pé e do topo; na escada de 10 m do teste a chapa do topo não atende (117 %).

Bloqueio: as três rodadas da revisão acabaram e a última correção só tem os testes. O item fica aberto no roadmap até o aceite.
Pendências: fila AS.5d.
