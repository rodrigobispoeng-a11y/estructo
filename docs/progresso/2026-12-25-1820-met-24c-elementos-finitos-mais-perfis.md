## 25/12/2026 — MET.24c: elementos finitos em mais perfis, na terça contínua e no enrugamento da alma

A verificação por elementos finitos da calculadora «Perfil metálico» passa a cobrir o que a MET.24a deixou de fora (hipóteses e conferência na D-3191):

- **Dupla cantoneira:** duas cantoneiras ligadas por chapas nas pontas e nos pontos intermediários da calculadora; aparece o modo de um perfil flambar entre as ligações.
- **Caixão de dois U ou dois Ue:** cordões intermitentes no espaçamento pedido, ou solda contínua, e a solda verificada com a força da barra reta e da barra torta
  (`conferir_solda` em `estructo/aco/caixao_dobrado.py`).
- **Terça contínua:** a linha inteira, com transpasse, alternância e folga dos furos. Na tela, escolhe-se a linha, um vão ou um apoio.
- **Enrugamento da alma:** comprimento de apoio da carga concentrada e das reações, na janela; a força entra pela mesa.

Revisão independente: corrigidos a carga assentada em cantoneira e tubo circular (erro na tela), a dupla cantoneira com carga no centro de cisalhamento (erro na tela), a terça
contínua, que dispensava a flambagem de combinações às vezes piores (até 5 %), e a malha alongada demais em linhas de muitos vãos, agora recusadas com aviso. Também a carga na
ponta do balanço, que assenta inteira.

Tempo: a terça de três vãos de 6 m leva de 4 a 5 minutos; os demais casos, de alguns segundos a 2 minutos. Roda em segundo plano, com «Cancelar».

Testes: `tests/test_aco_perfil_mef.py` e `tests/test_perfil_elementos_finitos_janela.py`. Capturas: `docs/capturas/MET.24c-*.png` (roteiro `tools/bench/capturar_met24.py`).

Pendências: parafusos do transpasse e da ligação da dupla cantoneira.

VALIDADO por Eng. Rodrigo em 25/12/2026: tela aprovada.
