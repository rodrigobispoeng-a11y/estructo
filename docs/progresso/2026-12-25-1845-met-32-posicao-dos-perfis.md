## 25/12/2026 — MET.32: posição dos perfis em relação à linha

**Pedido do Eng. Rodrigo (25/12/2026):** ferramentas para ajustar a posição dos perfis. Referência: a posição da peça no Tekla (no plano, na altura, giro e pontas).

**O que mudou**
- Janela «Posição do perfil», no grupo «Aço» do modelador e na vista de trabalho. Fica aberta e acompanha a seleção: nove lugares em volta da linha, giro, deslocamentos,
  pontas que passam ou param antes, setas com passo e «Encostar noutra peça». Cada mudança é um Ctrl+Z.
- A barra ganhou a posição nos campos dela, também no painel Propriedades. A viga usa o alinhamento, a excentricidade e o rebaixo que já tinha; o pilar, o ponto de inserção e o
  ângulo. A linha lançada não muda.
- O perfil sai no lugar novo no 3D, no IFC, na fabricação, no CNC e no Tekla. Na volta do Tekla, a linha é refeita com a posição que a barra tem.
- No pórtico, a excentricidade da barra deslocada entra por braço rígido, com critério para desligar (D-3390).
- Nas macros, a posição dada às barras fica quando a macro é refeita. A tesoura e o pilar treliçado não aceitam, e o giro continua sendo o da macro.
- Comandos da IA `posicionar_perfis` e `encostar_perfis`.

**Testes:** `tests/test_posicao_perfis_met32.py` (geometria e estática à mão: 12 kN a 0,20 m da linha dão 2,4 kN·m no apoio) e `tests/test_janela_posicao_perfis_met32.py`.
O modelo sem posição definida grava e assina como antes. O concreto armado e protendido não muda.

**Pendências:** ao juntar com a IU.TM (#2376 e #2379), dividir, unir e cortar a barra têm de zerar a ponta do lado cortado, e as propriedades novas entram na lista de
equivalentes do painel.

VALIDADO por Eng. Rodrigo em 25/12/2026: janela e botões aprovados como nas capturas (cartão, 18h41 de Cuiabá).
