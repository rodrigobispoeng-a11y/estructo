## 26/12/2026 — MET.29h: nó de treliça nas ligações do projeto e no 3D

- A lista «Ligações do projeto» reconhece o nó de treliça: barras de uma peça só que chegam ao mesmo ponto de um banzo ou pilar em I ou H. Os nós iguais ficam num grupo, também os que se repetem de cabeça para baixo (D-3267).
- A calculadora abre com o apoio, as barras, os ângulos, o lado da chapa em que cada uma fica e as normais de cada combinação do pórtico. Só a quantidade de parafusos por fila se muda ali; o resto vem do modelo.
- «Importar ligações» leva o detalhe ao 3D pela macro «Chapa de nó», que ganhou recuo, quantidade de parafusos e gabarito por barra, comprimento soldado e o contorno que envolve as barras. Macro antiga fica como estava.
- `lt.Diagonal` tem `vira` (quina para baixo) e `atras` (do outro lado da chapa); `ligacao_guardada` guarda as barras.
- Corrigido: travar a tabela de barras ao abrir disparava a sugestão de medidas e trocaria as já escolhidas. A tabela de parafusos não corta mais o nome quando o caso é comprido.
- Testes em `test_no_de_trelica_no_3d_met29h.py`, com o 3D comparado ao detalhe calculado, furo a furo, e as normais com a conta fechada do painel; telas em `test_no_de_trelica_tela_met29h.py`.
- Capturas: `docs/capturas/met29h-*.png` (`tools/bench/capturar_met29h.py`).
- Pendências: viga em U na alma ou em viga; barras de duas peças e banzo de duas peças no 3D.
