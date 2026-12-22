## 13/12/2026 — IU.F73: comandos com a placa de vídeo tão rápidos quanto sem ela

- Ramo empilhado no #1519 (IU.F68). A placa continua desligada por padrão (`ESTRUCTO_PLANTA_PLACA=1` liga).
- Causa medida no notebook (RTX 3070, OBRA-7, `tools/medir_comandos_placa.py`, que reparte o comando em comando,
  eventos e quadro e soma o que a placa fez): no TÉRREO a placa já empatava; na GARAGEM e no LAZER, depois de trocar
  de pavimento, todo comando fazia a placa desistir e o Qt pintar no lugar (+20 %). Dois motivos:
  1. a montagem em fatias recomeçava a cada aviso da cena (`_mudou`), e com algo mudando entre as fatias ela não
     terminava;
  2. uma rajada de ~6.800 avisos (o estilo da seleção repintando todos os itens: linhas das cubetas, figuras) não era
     explicada pelas caixas guardadas (linhas finas com caneta cosmética: a caixa do Qt é ~1 m maior que a dos
     registros), virava 49 consultas exatas e a placa remontava tudo.
  A hipótese do HANDOFF (o `changed` ligado custa o boundingRect em Python de cada item) não se confirmou: com o
  aviso desligado o tempo é o mesmo.
- Mudanças em `estructo_ui/desenho2d/placa.py` e `placa_tracos.py`:
  - a montagem não recomeça: o que muda entre as fatias fica anotado (regiões, postos, tirados) e vai para a
    atualização logo depois; antes de começar, a cena entrega os avisos que já estavam na fila (o redesenho que pediu a
    montagem), que são de itens que a montagem lê como estão;
  - a caixa de cada item na cena, como o Qt a manda no aviso (`sceneBoundingRect` com o alargamento das caixas nulas),
    fica guardada: região igual à caixa de um item guardado ou posto agora acha o item sem perguntar à cena;
  - item que só mudou a caneta (cor da seleção, tracejado) troca cor, espessura, sinais e tracejado nos registros que
    já tem, sem ler o caminho; item reposto com o desenho igual (cargas guardadas, cotas iguais) só muda de ordem;
  - com ordem nova os registros novos entram no fim e a ordem é refeita uma vez só.
- Teste novo em `tests/test_planta_placa_m1c.py`: comando no meio da montagem em fatias; a montagem segue e o
  resultado é igual ao de uma montagem inteira nova (registros, empilhamento e camada do Qt). Falha no código antigo
  (a montagem recomeçava). O oráculo dos comandos passa com os caminhos novos (seleção pela troca de caneta).
- Medida no notebook (RTX 3070, OBRA-7, n = 12, P50/P95 do mover pilar até o quadro na tela; Qt da 1ª rodada, a 4ª
  rodada do Qt teve carga na máquina):

  | pavimento | Qt (ms)      | placa antes (ms) | placa agora (ms) |
  |-----------|--------------|------------------|------------------|
  | TÉRREO    | 1.167 / 1.254 | 1.093 / 1.114   | 1.009 / 1.048    |
  | GARAGEM   | 336 / 343    | 406 / 421        | 217 / 229        |
  | LAZER     | 487 / 501    | 511 / 544        | 311 / 406        |

  Ctrl+Z igual. O quadro com a placa fica em ~6 ms nos três pavimentos (Qt 75–100 ms). No TÉRREO, ~900 ms do comando
  são dos cortes rebatidos (`corte_rebatido.secoes_do_pavimento` → `cubetas_da_laje`), iguais nos dois modos: fila
  do modelador, não da placa.

Pendências: rodada na Intel UHD (zoom do LAZER), diferença de pixels da GARAGEM na RTX, atualizar da placa ainda
40–65 ms por comando no notebook (ler os itens novos e reordenar a cena inteira), cortes rebatidos no comando.
