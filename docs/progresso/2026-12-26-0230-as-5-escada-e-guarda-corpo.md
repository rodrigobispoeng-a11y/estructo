## 26/12/2026 — AS.5: escada metálica e guarda-corpo

Duas macros novas na vista de trabalho, pelo mesmo painel das outras.

- «Escada»: pé e topo marcados de lado ou na planta; espelhos, patamares, degraus de chapa ou de grade, longarinas em U ou I, pé chumbado e topo preso na viga
  de aço ou de concreto. As chapas, os parafusos e as soldas nascem com a macro e se refazem com ela.
- «Guarda-corpo»: sobre as vigas e as longarinas escolhidas, com travessas, balaústres ou aberto, e rodapé.
- As longarinas e as travessas entram no pórtico com a carga dos degraus. O guarda-corpo só pesa no apoio (D-3633).
- Relatório «Perfis de aço»: degrau, pior montante e corrimão de cada guarda-corpo (`estructo/aco/escadas.py`).
- Correções achadas no caminho: a pega de um parafuso perto de ponta cortada em ângulo contava o corte como reto; a chapa a poucos centímetros de um parafuso
  ganhava furo sem ser apertada por ele; a conferência do contato das soldas para no primeiro toque (galpão com escada: 10,6 s para 5,5 s, medido com o perfilador).

Pendências: D-3631, travamento da longarina pelos degraus, espera o Eng. Rodrigo; fila AS.5b. Roteiro das capturas: `tools/bench/capturar_as5.py`.
