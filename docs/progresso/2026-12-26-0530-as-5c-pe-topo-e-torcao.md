## 26/12/2026 — AS.5c: pé, topo e torção da escada metálica

- `estructo/aco/pe_topo_escada.py`: placa do pé e ligação do topo com as forças do pórtico; torção do guarda-corpo na viga I e nos degraus da escada.
- Relatório «Perfis de aço»: grupo novo «Pé e topo de escada»; as contas da torção entram na linha do guarda-corpo.
- Corrigido: a solda da chapa do topo na viga não era criada no modelo (AS.5). Escada já lançada recebe a solda ao aplicar a macro de novo.
- A força no corrimão entra na longarina, no pé e no topo. Revisão independente: a torção passou a ser conferida em todas as vigas de apoio.
- Painel do guarda-corpo: «O piso segura a viga», desligado de partida.

Pendências: fila AS.5d.
