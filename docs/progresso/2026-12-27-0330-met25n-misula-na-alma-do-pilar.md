## 27/12/2026 — MET.25n: viga com mísula na alma do pilar

- A macro «Viga soldada» ganha a mísula de chapas, embaixo, em cima ou dos dois lados da viga, na mesa ou na alma do pilar. O enrijecedor do pilar vai para a altura da mesa da mísula.
  A mísula se puxa pelas alças no 3D, como a do joelho.
- A solda da mesa inclinada na alma do pilar passa a ser verificada; antes saía «as duas peças não se encostam».
- A aba «Soldas» confere a alma do pilar, dobrada para fora do plano pelas mesas de fora da viga, por linhas de plastificação e à punção (D-4002). Com enrijecedor por trás,
  confere a chapa e as soldas dele; sem ele, a solda conta só a largura efetiva da mesa. O momento da aba passa a sair em tf·m.
- A macro não para mais com erro quando o topo do pilar, lançado como barra, fica a menos de 1 m da viga: ela tentava ligar também o pilar na viga.

Revisão independente: reprovada na 1ª rodada. Corrigidos, com teste: a mísula rasa fazia a macro pular o enrijecedor de baixo; a mesa tão larga quanto a alma dava resistência infinita;
forças opostas se anulavam, e o enrijecedor contava, com até 50 mm de desnível; a força contrária da outra viga por perto não entrava; e o motivo do pilar de tubo. Na 2ª:
a altura da mesa oposta na viga inclinada saía até 36 mm fora, e chapas grossas mal se cruzando contavam como alinhadas.

Testes: `tests/test_misula_na_alma_met25n.py`, com as contas à mão e a fórmula do CIDECT. Capturas: `tools/bench/capturar_met25n.py`.

Pendências: a viga sem mísula na alma do pilar ainda não confere a flexão da alma; a mísula sobre chapa de topo na alma; a parede do pilar de tubo.
