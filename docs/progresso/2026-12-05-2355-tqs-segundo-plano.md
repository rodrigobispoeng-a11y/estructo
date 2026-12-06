## 05/12/2026 — Rodadas no TQS em segundo plano (todas as frentes)

Regra do Eng. Rodrigo (05/12/2026): as rodadas no TQS correm em segundo plano; primeiro plano só quando a rodada
precisa controlar a tela.

O que mudou:
- `tools/tqs_ponte/janelas.py`: a vigia (PB.2b) agora também minimiza, uma vez e sem ativar outra janela
  (SW_SHOWMINNOACTIVE), cada janela de topo do lote (gerenciador, NGERCRIT, PortMix, EAG, editor, a janela que a
  API abre). Se a pessoa reabrir uma delas, ela fica aberta. Caixas de mensagem continuam fechadas e registradas.
  Um TQS aberto antes da rodada não é tocado.
- Linha de comando para qualquer frente: `python tools/tqs_ponte/janelas.py [--registro ARQ] [--primeiro-plano] --
  python minha_rodada.py ...`.
- `montar_no_tqs.py`: segundo plano por padrão; `--primeiro-plano` desliga.
- Testes: `tests/test_tqs_segundo_plano.py`. As chamadas ao Windows (ShowWindow, IsIconic) não têm teste aqui.

Pendência: conferir numa rodada que nenhuma janela do TQS rouba o foco (a janela pode piscar até meio segundo antes
de minimizar).

Complemento (06/12/2026, com a frente CT-D4):
- Árvore de processos (Toolhelp32): um programa do TQS que descende de outro script vivo (Python, PowerShell, cmd…)
  é de outra rodada e fica de fora. Na R4h, 10 das 14 caixas fechadas vinham de outras sessões.
- Janela de topo com dona não é minimizada (segue a dona).
- Na linha de comando, o comando sobe sem console (CREATE_NO_WINDOW, SW_HIDE).
- Limite: um processamento interativo do usuário durante a rodada ainda pode ter caixas fechadas (sem lançador
  vivo no caminho, vale o horário).
