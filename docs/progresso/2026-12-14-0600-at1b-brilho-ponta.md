## 14/12/2026 — AT.1b brilho da ponta do trecho no «Articular um trecho»

Pedido do Eng. Rodrigo (como no TQS V26): aproximar o cursor da ponta de uma viga acende o pedaço junto ao apoio, do
lado do trecho que vai ser editado. A thread da troca de pavimento (#1577) passou essa parte para cá.

O que mudou: no comando «Articular um trecho», o brilho do comando (`COMANDOS_COM_PARTE`, `partes_do_comando`) mostra o EIXO (linha fina de 4 px, pedido do Eng. Rodrigo em 14/12/2026, «somente o eixo») do
pedaço do trecho da face do pilar até 20 % do vão (no máximo 1,00 m), do lado em que o cursor está. A escolha é a
mesma do clique (`articulacao_trecho.ponta_do_trecho`), e `planta.brilho_ponta` = (viga, s, lado) fica guardado.

Teste: `test_brilho_da_ponta_do_trecho_perto_do_apoio`. Capturas em janela real (xvfb):
`docs/capturas/AT.1b-brilho-ponta-inicio.png` e `-fim.png`.
