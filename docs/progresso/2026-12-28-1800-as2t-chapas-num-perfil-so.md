## 28/12/2026 — AS.2t: peso das chapas soldadas na peça do IFC de um perfil só

- A barra lida do IFC que tem um perfil só com chapas soldadas acima de 25 % do peso dele (piso, chapa corrida) ganha o peso delas como carga permanente. Antes só a peça de
  vários perfis ganhava (AS.2p, D-4470).
- Corrigido também na peça de vários perfis: a chapa corrida sobre um perfil que um nó no meio parte em duas barras ia inteira para uma delas, e agora cada barra leva o pedaço que está nela.
  A chapa que acompanha a peça curva se reparte pelos trechos.
- Revisão do IFC: o edifício lido antes não ganha a carga sozinho, porque o usuário pode já ter lançado o peso; sai o aviso com o peso de cada peça.
- Corrigido o aviso de peso no edifício girado, que contava errado a carga que vai até a ponta da barra. Na peça lida antes em que o usuário mudou a carga de uma barra, os outros trechos
  do mesmo perfil também ficam como estão, para o peso não entrar em dobro.
- Testes: reação e centro das cargas por conta manual, faixa de cinco chapas, chapa de ligação desprezada, perfil partido, peça curva (centro do arco), revisão, arquivo salvo e edifício girado.
- Medido nos três IFC de obra: nenhuma barra de um perfil só passa de 25 % (8.141 peças), nenhuma viga, e 64 pilares passam (até 40 %; chapa de base e chapas dos nós, 21,7 t nos 56 da etapa maior).
- Reler ou recalcular: só edifício lido de IFC com chapa corrida soldada em peça de vários perfis, partida por um nó. Nas obras medidas não há nenhum caso novo.
- Fila: o peso das chapas nas vigas e nos pilares do modelo; a chapa solta à mesma distância de duas longarinas, que muda de longarina com o giro.
