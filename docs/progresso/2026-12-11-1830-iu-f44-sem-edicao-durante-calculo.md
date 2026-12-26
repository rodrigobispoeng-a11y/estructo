## 11/12/2026 — IU.F44 Sem edição enquanto a outra linha lê o modelo

- Achado na IU.F43: o Ctrl+S (e todo `em_segundo_plano.executar`: «Refazer pelo cálculo», alojamento do pilar, abrir
  projeto) roda noutra linha com a janela modal de andamento aparecendo só depois de 400 ms. Nesse intervalo um clique
  ou atalho executava um comando enquanto a outra linha lia o modelo: o arquivo podia sair com um retrato pela metade e
  o salvar marcava como salvo o que não foi gravado (perda ao fechar).
- `em_segundo_plano._SemEntrada`: filtro na aplicação, só durante a chamada, que barra teclado, mouse, roda, toque,
  menu de contexto e soltar arrastado desde o primeiro instante; a tela segue redesenhando; passa só o soltar de um
  botão que já estava apertado quando o cálculo começou. Depois dos 400 ms a janela modal já barrava; agora é igual
  desde o começo. Nada muda na tela.
- `mcp_sessao.interface_ocupada`: com cálculo ou gravação em curso, o pedido da IA é recusado com «tente de novo».
- Testes (`tests/test_sem_edicao_durante_calculo_iu_f44.py`): eventos recebidos pelo widget contados à mão durante e
  depois do cálculo; soltar do botão já apertado; IA ocupada; Ctrl+S com clique no meio fica salvo e o arquivo tem o
  modelo inteiro. Três deles falham na base (conferido). 32 arquivos de testes que usam `em_segundo_plano`, a sessão
  da IA e o salvar passando.
