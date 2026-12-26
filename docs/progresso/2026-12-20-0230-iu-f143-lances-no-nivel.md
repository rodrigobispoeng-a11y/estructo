## 20/12/2026 — IU.F143: lances dos pilares no nível montados de uma vez

Frente do modelador. Depois do IU.F141/F142, o notebook ainda dava apagar viga no LAZER da OBRA-7 importada em ~56 ms
(planta) e 83 ms (com 3D). Na nuvem, o ajuste das lajes (`contorno_lajes.ajustar_lajes`) era ~19 ms do comando, e
~30 % dele era `secoes_dos_pilares`: `lance_no_nivel` pilar a pilar, cada um refazendo `Edificio.instancias`.

**O que mudou:** `elementos.lances_no_nivel_de_todos(edificio, pav_id, preferir)` monta as ocorrências uma vez e devolve
o `lance_no_nivel` de cada pilar, na ordem dos pilares (`_trechos_do_pilar` aceita as ocorrências prontas).
`secoes_dos_pilares` usa essa conta; se algum pilar quebra a conta, volta ao um a um de antes (mesmas exceções).

**Medido:** `secoes_dos_pilares` no LAZER 6,4 → 1,7 ms. Comando na nuvem (A/B × IU.F142, n = 10, duas rodadas
alternadas): TÉRREO mover viga 18–19 → 14, apagar viga 20–21 → 16 ms; LAZER apagar laje 17–19 → 15–16; LAZER apagar
viga sem diferença acima do ruído (35–36 → 35–38).

**Provas:** `tests/test_lances_no_nivel_de_todos_iu_f143.py` (igual ao pilar a pilar em todos os pavimentos do
edifício-modelo, as duas preferências, o mesmo objeto de lance; seções iguais); na OBRA-7 importada, todos os
pavimentos iguais.

**Pendências:** apagar viga com 3D no LAZER (vizinhos do recorte 3D ~5 ms, cópias das nervuradas no histórico).
