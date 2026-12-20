## 20/12/2026 — VE.16: troca de combinação sem criar os diagramas

Frente VE (visualizador de esforços), retomada em 20/12 com a liberação do Eng. Rodrigo («pode seguir»). O VE.14 já
estava na main (#1782); este item ataca o resto da troca de combinação na 06-LAZER.

O que mudou:
- `ve.cena`: com a estrutura sem ids repetidos (`_Avaliador.fila`, listas paralelas guardadas com a estrutura), os
  diagramas ficam num `_DiagramasEmVetor` (Mapping só de leitura, mesmas chaves e ordem) que faz cada `Diagrama3D`
  só quando lido, com os mesmos números (`_pontos_de_valores`/`_pontos_de_deslocamentos` de antes) e o guarda.
  `vetores["diagramas"]` passa a ser o próprio dicionário da cena e ganha `"laje"` (da geometria guardada).
- `atores_diagramas`: pelos vetores sem listar os diagramas (só o caminho barra a barra, com NaN, os lista);
  `ator_selecao` lê só os escolhidos; a janela acha as barras do elemento por `Cena3D.barras_do_elemento`.
- `tools/bench/perfil_troca_visualizador.py`: perfil da troca de combinação com o modelo guardado.

Medida (nuvem, OBRA-7, 06-LAZER, pickle `o7-portico-04-06`, rodadas alternadas main/ramo): CPU da troca de combinação
P50 115 e 123 ms → 90 e 85 ms. Igualdade: `igual_diagramas.py` main × ramo, 360 casos iguais.

Testes: `tests/test_ve16_diagramas_sob_demanda.py` (oráculo: a cena de antes, montada barra a barra com `fila` = None,
chave a chave e ponto a ponto; os atores VTK iguais e nenhum diagrama feito para a tela; id repetido vai pelo caminho
de antes).

Pendências: o resto da troca (~85 ms) é numpy dos atores (~27 ms), `cores_tqs` (~27 ms em duas chamadas) e 23 mil
rótulos (~6 ms); o Zoom «parado» relatado em 19/12 segue sem o caso do Eng. Rodrigo.
