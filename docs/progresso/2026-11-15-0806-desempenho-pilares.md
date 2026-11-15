## 15/11/2026 — Dimensionamento de pilares mais rápido

Pedido da frente Emitir: o `processar_pilares` do edifício-modelo (12 pilares, cerca de 10 lances,
18 combinações) passava de 30 min. Perfil: `menor_arranjo` → `_primeira_falha_de_secao` →
`aproveitamentos_n_constante` → `_theta_para_direcao` → brentq → `_t_para_normal` → integração.

### O que mudou (mesmos resultados, só menos trabalho repetido)

- `estructo/concreto/secao/elu.py` (`_t_para_normal`): a varredura em t vem de t = 3 para baixo e
  para na primeira troca de sinal; antes calculava as 13 amostras antes de procurar. Agora calcula
  só as amostras até a troca. Mesma raiz.
- `estructo/pilares/arranjos.py` e `arranjo_poligonal.py`: os aproveitamentos de cada seção, já
  calculados na busca da primeira falha, ficam num memo por arranjo e são reaproveitados na
  verificação dos grupos (a Escolha). Antes cada seção era verificada duas vezes.
- Caso de referência (pilar de dois lances, `_modelo(200.0)` dos testes): 25,3 s → 9,0 s, com a
  mesma escolha de arranjo e os mesmos aproveitamentos.

### Pendências

- O custo restante está em `_theta_para_direcao` (brentq sobre `_t_para_normal`) e na integração do
  concreto; vetorizar a integração fica como próximo passo se o Emitir ainda achar lento.
