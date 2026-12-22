## 15/12/2026 — IU.F119 Linha do degrau na face da viga que atravessa o nó, lida perto dele

Pedido: Eng. Rodrigo (15/12), cortar os tempos do modelador até as metas de desempenho avançadas; a planta por partes
tem de sair igual à conta inteira. Achado pelo `tools/bench/igual_planta.py` (IU.F118): a V805 do OBRA-7 LAZER saía
diferente depois de mexer na V806, a 5 m dela, já na main.

Causa: `_degraus_internos` põe a linha do degrau (onde o fundo muda entre dois trechos da viga) na face da outra viga
que atravessa o nó, com o alcance dela ao longo do eixo tirado do contorno INTEIRO da outra. A V802 é curva e vai até a
V806: o alcance pegava a ponta de lá, e a linha do degrau da V805 ia para y = 10,51, 2 m adiante do nó (y = 8,45), no
meio do vão. A V405 tinha o mesmo erro com a V806 (1,4 cm fora da face, a V806 com o último trecho fora de esquadro).

O que mudou (`estructo/planta.py`): `_alcance_na_faixa` recorta a outra viga pela faixa desta (com 1 cm de folga, para
a que só encosta na face) e por 1 m para cada lado do nó (Sutherland–Hodgman), e o alcance sai só dessa parte.

Desenho: `tools/bench/arestas_vigas.py` (novo) comparou as faces e degraus de todas as vigas, main × ramo: OBRA-2
(124 vigas) e OBRA-3 (94) iguais; OBRA-7 (402) só a V805 (a linha volta para a face da V802, y = 8,55) e a V405 (a
linha na face da V806, x = 18,80). Capturas antes × depois em `/mnt/project-files/estructo/modelador-f119/`
(`tools/bench/capturar_planta.py`, novo).

Testes: tests/test_degrau_face_perto_do_no_iu_f119.py (2, casos à mão: o recorte e o degrau com a outra viga em L;
na main o 2º caso dá x = 6, o canto da L) e os do T.10f (test_planta_encontro_t_como_tqs.py).

Prova de igual: `igual_planta.py` OBRA-7 sementes 1–4 sem diferença (antes: V805 nas sementes 2 e 4).

Ok visual do Eng. Rodrigo (cartão da thread, 15/12 15h50 UTC).
