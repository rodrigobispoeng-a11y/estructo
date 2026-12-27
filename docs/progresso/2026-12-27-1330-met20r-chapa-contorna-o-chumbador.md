## 27/12/2026 — MET.20r

Pedido do Eng. Rodrigo sobre a captura: com seis chumbadores, a chapa de nó do contraventamento parava acima do chumbador do meio, sem chegar à placa de base.

- A chapa contorna o chumbador: passa por cima dele e desce até a placa junto do pilar, soldada nos dois (D-3559).
- Verificação nova, «Chapa no recorte do chumbador», e a solda no pilar sobe até ela aguentar os 45 kN da força mínima. No galpão do exemplo, a chapa de antes, soldada só no pilar, usava 251 % da solda
  e 177 % da chapa; agora são 98 % no recorte e 22 % nas soldas.
- Com diagonais dos dois lados do pilar, as duas chapas descem.
- Na folha de chapas, a recortada sai de esquadro com as bordas (380 × 264 no exemplo), e não no retângulo de menor área, que inclinava o pé. Vale se o retângulo não
  cresce mais de 10 %. Outra chapa côncava, lançada fora de esquadro, também pode mudar de posição na folha e no CNC; a peça é a mesma.
- A calculadora leva a chapa recortada para a conta da base.
- `tools/bench/capturar_met20r.py <pasta> seis`: a calculadora com os chumbadores do meio no lugar da prancha.

Pendência: a calculadora mede a distância do chumbador à mesa do pilar só ao longo da alma e reprova o que fica ao lado da ponta da mesa, como no detalhe típico de seis chumbadores.
