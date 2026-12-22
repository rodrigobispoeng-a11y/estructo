## 16/12/2026 — CN.1: Cancelar sem travar (editor de armaduras, calculadoras e demais janelas)

Pedido do Eng. Rodrigo (16/12/2026): «ao clicar em cancelar no editor de armaduras, ou em alguma calculadora, as vezes o
programa trava e não fecha»; depois, «verifique o botão cancelar de forma geral aonde ele existir».

### Causa (registro do notebook, somente leitura)

- O Windows registrou dois travamentos definitivos (12/12 e 14/12, «aplicativo parou de responder»), ambos com o editor
  de armaduras aberto. O registro do Estructo não os tinha: a vigia só gravava quando a interface voltava.
- Antes deles, o editor refazia o detalhe pelo cálculo (`aplicar_no_editor` → `refazer_detalhe_pelo_calculo` →
  `em_segundo_plano.executar`). Em 15/12 o fechamento da janela principal rodou DENTRO do laço de espera desse
  cálculo e abriu a pergunta «Descartar?» ali.
- Mecanismo: durante o cálculo o filtro da entrada (IU.F44) barra cliques e teclas, mas o X da janela (e o Alt+F4)
  chega como fechamento do sistema e passava. O Cancelar do editor rodava no meio do cálculo e perguntava «Descartar
  as mudanças feitas no detalhe?»; a pergunta ficava sob a janela de andamento e sem aceitar clique, e o laço do
  cálculo só volta depois que ela for respondida: programa parado de vez, com a tela desenhando.

### O que mudou

- `em_segundo_plano`: o fechamento vindo do sistema fica barrado durante o cálculo (o `close()` do programa passa);
  a tela se solta assim que a linha termina (filtro fora, avisos desligados, janela de andamento escondida), e não só
  quando o laço de espera volta. Corrigido também o nome `mostrar` repetido (com aviso, a janela sempre aparecia).
- `andamento_passos`: o X também fica barrado enquanto o trabalho na linha da interface roda (o
  `ExcludeUserInputEvents` não o segura).
- `vigia_travamento`: parada de 10 s já vai ao registro enquanto dura («Interface travada (ainda parada)»), uma vez por
  travamento; o registro final continua.
- `desenho2d/placa`: soltar a placa de uma cena já destruída não levanta erro (14× no registro, ao fechar a planta).
- `tools/bench/varrer_cancelar.py`: clica o Cancelar de verdade em toda janela aberta pelos comandos.

### Medida (varredura na nuvem, projeto pequeno dos testes)

117 janelas: todas as de diálogo fecham pelo Cancelar/Fechar no primeiro ciclo do relógio da varredura (100 ms);
nenhuma pergunta escondida. Ficam abertas por desenho: o processamento global depois de cancelar (fica o resumo até o
Fechar; levado ao Eng. Rodrigo) e o painel Propriedades (o Cancelar cancela o comando, não fecha o painel). A
calculadora de laje leva 0,6 s para fechar pelo X (fila).

### Testes

`tests/test_cancelar_durante_calculo_cn1.py` (6): a pergunta aberta no meio do cálculo aceita o clique (no código antigo
só a válvula de 5 s a fechava), o X barrado e o `close()` do programa passando, a janela fecha normal depois do cálculo,
o andamento na linha da interface barrando o X, a vigia gravando o travamento ainda em curso e a placa de cena
destruída. Os testes de `em_segundo_plano`, `andamento_passos`, vigia, placa e do global passam (203).

### Pendências

- `_liberar_janelas_fechadas` (`gc.get_referrers`) apareceu 3× no registro com até 2,1 s depois de fechar uma janela;
  na nuvem a varredura do heap é de dezenas de ms: medir no notebook antes de mexer.
- VTK `Render()` parado no editor com a vista 3D (14/12): a vigia nova grava a pilha se repetir.

### CN.2 (mesmo PR)

Decisão do Eng. Rodrigo em 16/12/2026 (cartão, 19h36 Cuiabá): «Fechar sozinha ao cancelar». A janela do processamento
global fecha 0,3 s depois que o cálculo para, mesmo sem «Fechar ao terminar sem erros»; o que já estava pronto segue
para a janela principal e para os relatórios, como antes. `test_cancelar_na_janela` passa a conferir o fechamento.
