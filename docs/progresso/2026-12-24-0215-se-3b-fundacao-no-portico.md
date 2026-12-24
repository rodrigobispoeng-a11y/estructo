## 24/12/2026 — SE.3b: fundação discretizada ligada ao pórtico

- Critério `portico_molas_dos_blocos` ganha a opção 3: estacas com molas a cada metro. O vínculo da base recebe a rigidez do bloco com
  os termos cruzados (campo novo `acopladas`, fora do hash quando vazio), sem depender do módulo do concreto do pórtico.
- `molas_blocos.esforcos_das_estacas` devolve N, V, M e deslocamentos por estaca e por caso. Ainda sem tela nem relatório.
- Desligado por padrão: nenhum resultado muda. Pendências na D-2795 (blocos vizinhos, sondagens, fatores) e no SE.3d.
- Revisão independente: a torção do bloco ia quase toda para a mola do critério e não às estacas; agora é só do grupo, com teste.
