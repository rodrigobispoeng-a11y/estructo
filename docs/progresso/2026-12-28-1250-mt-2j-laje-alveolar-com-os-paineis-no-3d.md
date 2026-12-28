## 28/12/2026 — MT.2j: laje alveolar abaixo de 50 ms com os painéis no 3D

- Só medida, sem mudança no programa. Notebook, com o `manifold3d` 4.0.0 numa venv temporária (autorizada pelo Eng. Rodrigo e já apagada) e os 1.152 painéis no 3D; antes `0b6dba79`,
  depois `4a832b1a` (MT.2i), 3 rodadas de 9 voltas, alternadas, com o CI parado e o Tekla e o CYPE abertos e ociosos. Mediana das rodadas:

  | Caso | Até o quadro | Depois do quadro | Voltas até 50 ms, de 27 |
  |---|---|---|---|
  | Só planta, viga de 16 lajes | 49,3 para 38,9 ms | 139 para 80 ms | 15 para 24 |
  | Só planta, capa de 48 lajes | 45,8 para 36,9 ms | 112 para 91 ms | 23 para 27 |
  | Planta e 3D, viga de 16 lajes | 51,7 para 37,6 ms | 192 para 137 ms | 7 para 26 |
  | Planta e 3D, capa de 48 lajes | 46,7 para 38,6 ms | 135 para 116 ms | 20 para 27 |

- Passa de 50 ms: a primeira volta da viga só na planta (97, 69 e 64 ms nas três rodadas) e uma volta de 53 ms com o 3D.
- O notebook rodou mais rápido que nas medidas da MT.2h e da MT.2i, também na versão de antes, e a causa não foi investigada: só se compara antes com depois dentro da mesma medida.
- O ambiente do programa no notebook segue sem o `manifold3d`: instalar os pacotes do `requirements.txt` ao atualizar a pasta local.
