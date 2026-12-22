## 11/12/2026 — IU.F43 Salvamento automático fora da linha da interface

- Pedido do Eng. Rodrigo: tudo quase instantâneo em obras grandes. O salvamento automático (J.23) gravava na linha da
  interface, sem janela: OBRA-7 0,93 s de tela parada a cada intervalo (~0,45 s do texto do projeto, `_linhas`; o resto
  SQLite e a cópia da versão anterior).
- `arquivo.preparar_gravacao(projeto, memo)`: o texto (linhas e manifesto) tirado agora e `gravar(caminho)`, que só
  escreve. `salvar` passa por ela (mesmo arquivo).
- Janela: o temporizador chama `salvar_automatico(segundo_plano=True)`. Fase «texto» noutra linha, com uma cópia dos
  textos guardados dos documentos (um texto lido no meio de um comando nunca entra no guardado); a tela aceita o
  resultado só se `_marca_do_modelo` (revisão do projeto, histórico, pilhas, configurações, alteração fora das
  pilhas) não mudou e não há cálculo em curso (toda alteração do modelo passa pelos comandos: marca igual = retrato
  inteiro); senão nada é gravado e tenta de novo em 10 s. Fase «disco» noutra linha: `guardar_versao` e o arquivo
  novo. Ao fim, o mesmo do Ctrl+S (`_depois_de_salvar`); com comando durante a gravação, o projeto fica alterado.
  Ctrl+S, abrir outro projeto e fechar a janela esperam o salvamento em curso. O preparo dos textos com a tela parada
  (IU.F37) espera também. Chamado sem `segundo_plano`, tudo como antes (testes do J.23).
- Medido na janela (OBRA-7, xvfb): chamada 0,93 s de tela parada → 0,01 s; o salvamento termina em 0,85–1,1 s com a
  tela respondendo, maior parada 0,12–0,19 s (o codificador de JSON e o SQLite em C seguram o GIL por pedaços).
  Arquivo igual byte a byte ao `arquivo.salvar` do mesmo projeto.
- Testes (`tests/test_salvamento_automatico_segundo_plano_iu_f43.py`): `preparar_gravacao` = `salvar` byte a byte e o
  retrato não leva o que muda depois; arquivo e versão anterior corretos, texto na linha «salvamento-automatico»;
  comando durante o texto descarta e a nova tentativa grava os dois pilares; comando durante a gravação deixa o projeto
  alterado com o retrato no arquivo; Ctrl+S e fechar esperam; falha no disco vai à barra sem caixa.
- Pendência: no Ctrl+S o texto roda em `em_segundo_plano` e a janela modal só aparece depois de 400 ms; avaliar a
  mesma marca do modelo ali.
