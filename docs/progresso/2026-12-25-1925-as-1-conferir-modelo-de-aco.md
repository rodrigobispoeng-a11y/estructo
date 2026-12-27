## 25/12/2026 — AS.1: conferir o modelo de aço

- «Conferir modelo», na vista de trabalho e na faixa do edifício metálico, lista os choques e erros do próprio modelo de aço. Clicar num caso escolhe as peças e leva o 3D até o lugar, com a parte em comum em vermelho.
- Acha: peça repetida, choque (perfil, chapa e parafuso), parafuso sem pega ou curto, furo perto da borda (NBR 8800:2024, 6.3.11), furos próximos (6.3.9), sem espaço para a chave ou para entrar, solda sem contato,
  peça solta e encontro sem ligação.
- A conta usa os sólidos da vista 3D, com cortes, furos e tubos ocos. Encostar não é choque: a parte em comum precisa ter 1 mm de espessura média, ou 45 % da espessura da peça mais fina quando ela tem menos de 2,2 mm.
- «Ignorar» guarda o aceite no projeto e se desfaz com Ctrl+Z. O caso volta à lista quando a medida piora mais de 1 mm ou quando as peças mudam de posição entre si. Se a estrutura inteira anda junto, ele continua ignorado.
- Oráculos à mão: duas chapas cruzadas (V = 5.000 mm³, A = 3.100 mm², 3,2 mm), folgas e entradas logo acima e logo abaixo de cada limite.
- No galpão de exemplo, as macros de ligação não geram caso falso. A conferência achou sozinha o defeito já registrado na D-3265: na cobertura, a chapa de topo passa do topo do pilar.
- Revisor: na primeira rodada, a solda escondia o choque junto da ponta, chapas de 1 a 2 mm escapavam, o aceite voltava com furos empatados e escondia furo novo do mesmo grupo, a viga inclinada não se encontrava com
  os pilares e a lista não avisava quando a janela Edifício mudava o modelo. Tudo corrigido, com teste.
- Defeito da macro que a conferência mostra: com o pilar a 90°, a chapa de nó afasta só uma ponta da diagonal, que entra 1,4 mm na chapa.
- Tempo: 0,5 s em um galpão de 265 barras.
- Limites: a pega de parafuso em viga inclinada não se confere; o concreto e as peças lidas de IFC ficam de fora (AS.1b).
- Hipóteses: D-3480 (espaço da chave) e D-3481 (encontro sem ligação).
