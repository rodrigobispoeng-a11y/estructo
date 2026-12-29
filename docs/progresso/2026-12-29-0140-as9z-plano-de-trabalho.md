## 29/12/2026 — AS.9z: plano de trabalho pela face, com os pontos presos nele

Pedido do Eng. Rodrigo de 29/12/2026: um plano de trabalho como a UCS do Advance Steel, com a vista em 2D e o desenho contido no plano.

- «Plano pela face», no 3D: aponta a face de um perfil ou de uma chapa, mostra o plano e os eixos, e o clique abre a vista dela em 2D. A horizontal da vista é a reta de nível e a vertical
  aponta para cima; de pé, a vertical é a cota; deitada, é a planta.
- «Plano por 2 pontos» e «Plano por 3 pontos» também se marcam no 3D, em qualquer nó ou ponto do espaço. Os três ficam no grupo «Plano de trabalho» da aba Estrutura.
- «Prender no plano»: o ponto capturado fora do plano vale pela projeção nele. Ligada nas vistas criadas (D-4132).
- Apontar um plano que já existe abre a vista dele. «Mostrar o que está fora do plano» passou a se chamar «Ver fora do plano», para caber na barra de baixo.

Testes: `tests/test_plano_pela_face_as9z.py`, com os planos calculados à mão, e as suítes da vista de trabalho. Capturas e GIF: `tools/bench/capturar_as9z.py`.

Revisão: duas correções (coordenada digitada com a ferramenta da face; a caixa ligada numa vista pronta depois de apagar a criada), com teste.

Pendente: a face de peças de concreto (use três pontos). Seguem o fechamento por contorno, a abertura num comando só e os arremates escolhendo as telhas.
