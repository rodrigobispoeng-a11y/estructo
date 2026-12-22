## 17/12/2026 — FA.2: apagar a tag não apaga o ferro

Pedido do Eng. Rodrigo (17/12/2026 8h39 Cuiabá): «apagar uma tag inteligente também está apagando o ferro; ao selecionar
a tag e apagar, somente a tag deve ser apagada».

O que mudou: `comandos_documento.apagar_conjunto` (Delete dos editores de documento) apaga sozinha a chamada com estilo
de tag («Tag do ferro», estilo `ferro`; «Tag inteligente», estilo `tag`). A tag continua no conjunto do ferro: apagar o
ferro ainda a leva junto.

Testes: `tests/test_tag_do_ferro.py` (2 novos); os testes de tag, apagar, conjunto, chamada e tarja passam.
