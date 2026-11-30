## 23/11/2026 — Editor de armaduras: ferro pela face, cópia vinculada cotada e marca automática

Pedidos do Eng. Rodrigo (22/11/2026, 19h30 a 20h05 Cuiabá):
- «Ferro genérico» reconhece a face do elemento (`estructo/desenho/insercao_face.py`): perto da face, a linha da face
  no cobrimento (c + φt + φ/2, NBR 6118:2023 7.4.7.2) aparece pontilhada e o clique cai nela; o clique perto de outra
  face acrescenta a dobra no encontro das duas linhas; pontos alinhados saem na conclusão;
- a viga informa o contorno, o cobrimento e o estribo em `aplicacao["insercao"]`;
- ao concluir, o ferro fica como vista na elevação (`Ferro.vinculo`, não conta na tabela) e a cópia cotada vai 2 cm de
  papel acima (face de cima) ou abaixo (face de baixo), com as medidas de cada trecho e a chamada saídas do ferro
  (`Ferro.cotas_trechos`); grips e janela do ferro levam o vinculado junto (`comandos_documento._com_vinculo`);
- marca automática: a do ferro igual que já existe, senão a seguinte;
- janela do ferro: o pino não aparece; o detalhamento assume o mínimo da NBR 6118 (Tabela 9.1);
- snaps do editor: + Perpendicular e Mais próximo; Hachura de canto a canto.

Testes: tests/test_forma_ferro.py (oráculos à mão: afastamento 3 + 0,5 + 0,5 = 4 cm; L 196,5 → «197» e 38,5 → «39»).
Pendências: a cópia ainda não procura espaço livre entre as rebatidas; faces do corte (1:25) entram como as da
elevação; furos em viga no editor; pilar no editor (lances, copiar lance, seção, engarrafamento).
