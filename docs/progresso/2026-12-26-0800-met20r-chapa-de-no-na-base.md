## 26/12/2026 — MET.20r: chapa de nó do contraventamento na conta da placa de base

- Junta num ramo só as pilhas das bases (MET.20n a 20s) e das chapas de nó (MET.22b a 22b9).
- `aplicacoes/nos_na_base.py`: a chapa de nó da prancha, refeita sobre a placa e os chumbadores da ligação, nos eixos da base; as forças das barras saem do pórtico na mesma combinação (D-3558).
- `ligacao_tipos._no_na_base`: a chapa até a seção de Whitmore, soldada na placa e no pilar, e a força da barra ali. Os `casos` continuam a reação inteira; o pilar leva o resto.
- Grupos: só dividem o detalhe os pés com contraventamentos de mesmo perfil e direção. A ligação com a chapa mudada ou fora da conta sai como desatualizada.
- Chumbador no plano da chapa de nó (seis ou mais): a chapa sai soldada só no pilar, acima da ponta deles (D-3559). Antes a ponta ficava no eixo, com aviso.
- O detalhe, a lista da ligação e a vista 3D levam a chapa inteira; a conta, até onde a força entra.
- Duas barras na mesma chapa: cada faixa só até a bissetriz entre elas, sem sobrepor peças. Pilar girado em relação à diagonal: a força fica no plano da chapa.
- Na calculadora, a força da diagonal tem coluna própria na tabela de casos; juntar bases digitadas com diagonais diferentes é recusado.
- Testes: `tests/test_no_na_base_met20r.py`, com equilíbrio à mão e a geometria do galpão. Capturas por `tools/bench/capturar_met20r.py` e `capturar_met22b.py` (`seis tubo`).
- Nove revisões independentes, a última aprovada. As oito primeiras reprovaram, e cada achado foi corrigido com teste: pilar girado; duas diagonais na mesma chapa; força digitada
  que se perdia ou ia para outra diagonal ao juntar, renomear, separar, atualizar, redesenhar e ajustar; calculadora que não abria depois de renomear a diagonal.
- Ajuste visual pedido pelo Eng. Rodrigo: o 3D da calculadora mostra a chapa inteira, com a ponta da barra. É só desenho; a conta segue até o corte. A etiqueta de força
  fica só no chumbador, mesmo quando a barra tem o nome dele (B1). Duas revisões, a última aprovada. Ligação guardada antes disso mostra a barra depois de atualizada pelo projeto.

Pendências: MET.20t. O pé espelhado (diagonal para o outro lado) fica em outro grupo, mesmo com o detalhe igual girado de 180°.
