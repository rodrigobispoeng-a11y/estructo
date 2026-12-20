# 20/12/2026 15h00 UTC — IC.1 inserção por coordenadas no lançamento

Pedido do Eng. Rodrigo (20/12): conferir que, no lançamento de pilar e viga, dá para digitar as coordenadas antes do
1º ponto (o pilar preso ao cursor vai para «0,0») e, na viga, clicar o início e digitar o fim.

- Conferido com teclas reais na planta (teste novo `tests/test_insercao_por_coordenadas.py`): pilar em «x,y» antes de
  qualquer clique, viga com os dois pontos digitados («x,y» e «@dx,dy» ou «x,y» relativo ao 1º ponto, como no TQS) e
  viga clicada no início e digitada no fim (`#x,y` absoluto). Coordenada ocupada avisa na barra de estado (C-01).
- Falha encontrada: a entrada de coordenadas mora na barra da janela e, com a barra de opções do lançamento, cai no
  «»; o que se digitava não aparecia em lugar nenhum. Agora o texto aparece num quadro junto à prévia
  (`eco_entrada`, sobre a planta), como a entrada dinâmica dos CADs; some no Enter, no Esc ou com o texto apagado.
- Captura: `tools/bench/captura_insercao_coordenadas.py`.
- Pendência: ok visual do Eng. Rodrigo no quadro.
