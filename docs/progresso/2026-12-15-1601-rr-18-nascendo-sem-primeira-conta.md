## 15/12/2026 — RR.18 planta com pilar nascendo sem a 1ª conta jogada fora

Frente RR (thread «Cortar o tempo do processamento global (2)»).

- Perfil por amostras de todos os processos (py-spy) e linha do tempo das tarefas (`tools/bench/linha_do_tempo/`) no
  global da OBRA-7 a frio (nuvem, 3 processos, sem pilares nem fundações): ~600 s de processador iam na 1ª conta das
  plantas com pilar nascendo em viga (a carga do pilar pela descida das grelhas de cima, D-995), que se jogava fora
  quando a planta se refaz com a normal do pórtico (S.13c).
- Agora, com 3 processos ou mais e o pórtico a caminho, essas plantas não fazem a 1ª conta: só a refeita pelo
  pórtico. Sem pórtico no fim, ou se a refeita falhar, fazem a 1ª conta como antes (com a descida, a troca pelo pórtico
  e o erro da refeita). As plantas ficam na ordem do edifício em `vigas` e `erros_vigas`.
- Única diferença (revisor): a planta cuja descida falharia (uma grelha de cima que não monta) e cuja refeita pelo
  pórtico dá certo antes ficava com o erro da descida; agora fica com o resultado da refeita, que é o que o global usa
  quando as duas contas dão certo. Erro de modelo falha nos dois caminhos, como antes.
- OBRA-7 com RR.17–RR.19: global 1.014 → 798 s; vigas `7b301c964305` e documentos `9143ba07197b` iguais à main.
  OBRA-3 (global inteiro): 150 → 147 s, vigas `3b08806f9eca` e documentos `d75f9de8bbe7` iguais.
- Testes: `tests/test_rr18_nascendo_sem_primeira.py` (a planta sai só pelo pórtico, 40,0 kN no caso isostático do
  S.13c, sem o aviso da descida; a refeita que falha faz a 1ª conta), mais os de RR.8 e S.13c.
