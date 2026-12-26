## 19/12/2026 — JA.8e: Central de critérios sem montar a tabela escondida

A Central abre na vista de cartões, mas a cada atualização (ao abrir e a cada edição) refazia a tabela de todos os
critérios da vista Tabela, escondida: ~300 linhas com dicas e o `resizeColumnsToContents` (~0,2 s na OBRA-7).

- `JanelaCriterios.lista` vira propriedade: a tabela fica marcada como desatualizada e é refeita quando a vista
  Tabela aparece (`mostrar_vista`) ou quando alguém a lê; com a vista Tabela à mostra, é refeita na hora, como antes.
  Por dentro, filtro e seleção usam `_lista` (só linhas escondidas e seleção, sem o conteúdo).
- `tools/bench/medir_aberturas.py` e `perfil_comando_janela.py` apagam os objetos do `deleteLater` a cada volta (o
  `processEvents` não apaga; no app o laço do `exec` apaga). Sem isso cada Central medida ficava viva (+4 mil widgets
  por abertura) e as aberturas seguintes ficavam mais lentas: os P50 antigos da Central estavam inflados.

Medidas (OBRA-7, nuvem, xvfb, P50, roteiro corrigido, alternado com a main 3302298): Central 490 → 289 ms; só os
alterados 296 → 48 ms. Na mesma rodada: Ler cargas 935 → 84, Esquema 637 → 159, DWG 404 → 163, Estilos 827 → 165,
Dados do edifício 326 → 262, Durabilidade 301 → 283 ms (JA.8b a JA.8d).
Fila: blocos de 0,1–0,4 s enquanto os cartões da Central entram aos poucos (relayout do conteúdo inteiro a cada
cartão); fechar uma janela de comando trava ~0,2 s (`gc.get_referrers` do IU.F22).
Testes: `tests/test_criterios_lista_ja8e.py` (oráculo: a janela com a vista Tabela à mostra) e os 464 dos critérios.
