## 14/12/2026 — IU.F86 Planta pela placa de vídeo desligada por padrão

Eng. Rodrigo (14/12, 03h UTC): «desenhar pela placa não foi muito bom, muitos problemas têm ocorrido depois disso;
estou pensando em seguirmos outra abordagem». Depois do IU.F78 (placa ligada por padrão) apareceram no notebook: pavimento
fixo (IU.F84), pré-seleção, Mover e caixa de seleção (IU.F85), e de novo pré-seleção falhando às vezes e um desenho
estranho ao mover uma sapata.

O que mudou: `placa.ligada()` só é verdadeira com `ESTRUCTO_PLANTA_PLACA=1`; sem a variável, a planta é desenhada pelo Qt
(com a imagem guardada da M1a), como antes do IU.F78. O código da placa, o ADR-0018 e os testes em janela real ficam.

Testes: `tests/test_placa_desligada_iu_f86.py` (padrão desligado; só «1» liga); testes da placa (ligam com «1») passam.

Pendências: antes de religar, roteiro de gestos em janela real com o mouse de verdade (o QTest entrega o movimento sem
rastreio e escondeu o IU.F85), no notebook, nas duas placas.
