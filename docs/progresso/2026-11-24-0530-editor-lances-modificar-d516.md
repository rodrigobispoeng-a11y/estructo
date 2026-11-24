## 24/11/2026 — editor: lances do pilar, aba Modificar e opções do ferro de laje (D-516)

Pedidos do Eng. Rodrigo (24/11/2026, «pode fazer» e «faça 2 e 4 na sequência»), da lista
editor-armadura/REQUISITOS-EDITOR-UNICO.md.

## O que mudou

- Pilar no editor, grupo «Lances»: «Lance abaixo» e «Lance acima» navegam pelos lances do pilar em todos os documentos
  dele, na mesma janela (no mesmo documento enquadra o lance; em outro, grava a edição e troca, como a planta da laje).
  O gerador grava `aplicacao["lances"]` (id, nível, cotas); a ordenada do desenho é a cota. «Copiar lance» leva o
  alojamento, os grampos e as ferramentas de seção de um lance para outro de seção igual (`pilares.lances_editor`); o
  alojamento copiado passa a ser o único aceito no destino e, se não atende, o aviso diz e o erro vai à Central.
- Aba Modificar: Estender (janela, base e destino), Apagar (o ferro inteiro, como o Delete), Selecionar semelhantes
  (ferros da mesma bitola e aço; demais objetos do mesmo tipo e nível) e Detalhe típico (a biblioteca do escritório,
  explodido no nível «Desenho do usuário», no tamanho do papel). `desenho.editor_modificar`.
- D-516 (ferro de laje): fator de alternância no C= e na tabela; ferro em nervura com C/NERV; ferramenta «Cotar ponta»
  com a cota ligada ao ferro. Dobra de suspensão continua só gravada (aberta: falta a representação na planta).

## Testes

- `tests/test_lances_editor_pilar.py`, `tests/test_editor_modificar.py`, `tests/test_ferro_laje_d516.py` (novos);
  `test_ferramentas_documento.py`: lista das ferramentas com as três novas.
- Rodados só os testes do item e os do editor, pilares e lajes ligados a ele.

## Pendências

- Dobra de suspensão (D-516): como desenhar na planta.
- A cota da ponta não acompanha o ferro esticado depois (no TQS é associativa).
- Capturas em /mnt/project-files/estructo/capturas/editor-lances-modificar/.
