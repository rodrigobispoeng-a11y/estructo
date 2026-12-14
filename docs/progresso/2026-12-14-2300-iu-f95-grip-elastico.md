## 14/12/2026 — IU.F95: grip da viga e do pilar só com a linha elástica

Pedido do Eng. Rodrigo (14/12/2026 16h13 UTC): «no TQS, o grip (estender, encurtar, etc.) de vigas e vértices de pilares
gera somente uma linha elástica com as coordenadas do ponto; só quando o clique no ponto final é feito, a planta se
atualiza na hora».

O que mudou: `_previa_do_grip` (estructo_ui/planta/selecao.py) não desenha mais o contorno do pilar ou a polilinha da
viga com o vértice novo (`_grip_so_elastico`); fica a linha elástica tracejada da origem do grip ao cursor (que já
existia, `ponto_de_referencia`) e as coordenadas X/Y e a distância na barra. O grip de texto, cota, furo, hachura e
linha de construção segue com a prévia dele. O clique final aplica o comando como antes (planta atualizada na hora).

Teste: `tests/test_grip_elastico_iu_f95.py` (viga e pilar: sem prévia, elástica da origem ao cursor).

Ok visual do Eng. Rodrigo em 14/12/2026 17h29 UTC.
