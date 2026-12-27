## 25/12/2026 — MET.20e: macros de linhas de corrente, fechamento e mão-francesa

- Três macros novas na vista de trabalho, com prévia, painel de valores e edição posterior, como as da MET.20d:
  - Linhas de corrente (D-3147): um clique numa terça traz todas as da macro; retas, inclinadas e escora.
  - Fechamento (D-3148): dois cantos da parede; longarinas de pilar a pilar, montantes quando o vão passa de 6 m, oitão até a cobertura e correntes da parede.
  - Mãos-francesas (D-3149): dos banzos superiores ou vigas de cobertura escolhidos, para todos os pórticos.
- Mudar a tesoura ou as terças refaz as macros que encostam nelas, no mesmo desfazer.
- O vento da parede vai às longarinas, com a sucção local dos cantos, e o que sobra aos pilares; as reações somadas do vento não mudam.
- Verificação: a terça conta com a linha de corrente que chega a uma inclinada; o banzo inferior e a viga de cobertura, com a mão-francesa presa a terça
  contraventada; flecha do vento nas longarinas e nos montantes.
- Tela: desfazer, refazer e enquadrar passaram para a segunda barra, para as oito macros caberem numa janela de 1.600 px; a instrução comprida quebra de linha
  em vez de alargar a janela; correntes e mãos-francesas só mostram o nome quando escolhidas sozinhas.
- Galpão de exemplo de 12 × 15 m com tudo lançado: 279 de 279 trechos atendem. Teste: `tests/test_macros_metalicas_met20e.py`; capturas por
  `tools/bench/capturar_met20e.py`.
- Só vale para peça de aço: sem barras metálicas, nada muda no concreto armado e protendido.
- Revisão independente: três correções do lado inseguro, com teste (vento até a cobertura no oitão, mão-francesa só fora do plano da tesoura, aviso com
  o nome das peças de fechamento sem vento); quatro águas em duas naves com uma macro só.
- Pendências: aviso com o nome da barra quando se apaga o apoio de uma macro; força mínima de travamento, aberturas no fechamento, fundação do montante.
