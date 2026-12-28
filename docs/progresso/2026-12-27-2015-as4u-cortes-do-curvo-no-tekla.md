## 27/12/2026 — AS.4u: cortes das ligações na barra curva no Tekla

- O perfil curvo ligado nas pontas vai ao Tekla como está no 3D: acaba no corte quando ele é no esquadro e, fora dele, passa do plano e é cortado por ele.
  Antes ia inteiro, até o eixo do pilar, com aviso (D-3732).
- Na volta, a barra movida ou curvada no Tekla continua de eixo a eixo aqui. A curva feita lá e ligada aqui é reconhecida como a mesma.
- A ponte (`PonteTekla.cs`) tira os cortes do envio anterior antes de conferir o giro da peça curva.
- Continua inteira, com aviso, a peça em que o plano pegaria outra parte do arco ou que passaria de meia volta.
- Testes: contas de círculo da AS.4f para o ponto do plano e a sobra; a peça enviada sem o que os planos tiram tem a caixa do sólido do 3D; mover, inverter e
  endireitar no Tekla simulado.
- Revisão independente: corrigidos a barra a prumo que voltava espelhada, o U que virava ao andar mais de meio vão e as metades de um anel tomadas por uma só.
- Tekla real (28/12/2026, uma rodada autorizada pelo Eng. Rodrigo, `tools/bench/tekla_curvos_cortados.py`, sem salvar o modelo): 7 barras em cinco etapas, caixa
  a até 1,0 mm da do 3D. Medidas e a regra do volume que o Tekla informa na D-3732.
- Pendência: o Tekla avisou de um parafuso perto demais da borda depois da rodada; não se identificou de qual ligação.
