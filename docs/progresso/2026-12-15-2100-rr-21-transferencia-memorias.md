## 15/12/2026 — RR.21 transferência ao pórtico com a memória do solver para todas as grelhas

Frente RR (thread «Cortar o tempo das flechas no global»).

- Depois do RR.20, o resto das flechas ficou espalhado pelo solver (rigidez das barras mudadas, leitura dos esforços,
  fatoração); cortes miúdos (cargas locais reaproveitadas, barra sem `replace`) ficaram no ruído e foram descartados.
  As três filas de flechas já terminam juntas (~105 s).
- Transferência ao pórtico da OBRA-7 (py-spy com os processos, `-s`): 119 s reais, dos quais ~40 s refazendo eixos
  e rigidez dos elementos das grelhas e ~14 s no hash dos snapshots. Cada grelha se resolve em quatro passos
  (hiperestático, pilares em laje, giros da laje, transferência) com a mesma rigidez, mas o limite das memórias da
  geometria e da rigidez (`nucleo._limite`) acompanha o maior problema (uma grelha) e as ~27 grelhas se apagavam
  umas às outras entre os passos.
- `nucleo.memorias_ampliadas(n)`: no bloco, as memórias guardam até 1,5 × n elementos; ao sair, as que passaram do
  limite de fora se apagam (o pórtico, depois, não usa os elementos das grelhas). `transferir_edificio` (Modelo IV)
  usa o bloco com a soma das barras das grelhas.
- OBRA-7 (linha do tempo, main × ramo, mesmo container, GRUPOS=formas,grelhas,portico): transferência 114 → 98 s;
  global completo sem pilares com vigas d27414bdb720 e documentos 9143ba07197b iguais.
- Testes: `tests/test_rr21_transferencia_memorias.py` (limite só dentro do bloco; pórtico transferido igual com e
  sem a memória ampliada).
- Roteiros: `tools/bench/perfil_funcao/` (cProfile de uma função dentro do global) e `transferir_edificio` na
  `linha_do_tempo`.
- Pendências: hash dos snapshots das grelhas na transferência (~14 s); flechas restantes (~105 s em 3 processos).
