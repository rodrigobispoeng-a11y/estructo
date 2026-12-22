## 19/12/2026 — IU.F139: referências do snap com o bloco da laje reconhecido em C

Frente do modelador (Osnap ≤ 5 ms). As referências do snap são refeitas no 1º movimento do mouse depois de cada comando.
No LAZER da OBRA-7 (3.496 figuras, 3.284 cubetas) a soma levava ~5,6 ms sozinha: ~3 ms no laço que lia o id de cada
cubeta para achar o fim da sequência da laje e ~1 ms em conferir se o bloco tinha ponto já visto (`isdisjoint`) antes de
juntá-lo (`update`), duas passadas pelos ~14 mil pontos.

**O que mudou:** `planta.referencias_de_snap` procura o bloco guardado da laje (IU.F116) pela 1ª cubeta e o aceita se as
figuras seguintes são as mesmas (comparação em C, `map(operator.is_)`) e a sequência da laje acaba nelas; senão, o laço
de antes. `_SomaSnap.bloco` junta os pontos numa passada e confere pelo tamanho do dicionário; se algum ponto já estava,
o bloco fica marcado (`repete`) e a soma recomeça sem o atalho (`_BlocoRepetido`); marcado, o bloco segue ponto a ponto.

**Testes:** `tests/test_snap_blocos_reconhecidos_iu_f139.py` (oráculo: a conta inteira de antes do IU.F103 e as matrizes
da conta preguiçosa): laje que cresce, encolhe, é partida ou repetida depois do bloco guardado; bloco com ponto já visto
recomeça e fica marcado; 80 plantas ao acaso com edições. `tools/bench/refs_snap.py IGUAL=1`: todos os pavimentos da
OBRA-2, OBRA-3 e OBRA-7 iguais à conta inteira.

**Medidas:** LAZER, `refs_snap.py` A/B × main (n = 21, LAZER e GARAGEM carregados): 8,1 → 5,2–6,2 ms; só o LAZER:
5,6 → 4,2 ms.

**Largados (medidos):** tirar da cena as cubetas da laje junta (cena à parte, consultas trocando o item da laje pelas
cubetas): zoom com a planta toda −1 a −1,5 ms (P50 24–26 → 23–25), pouco para o risco no clique e nas consultas da
cena (o 1º ensaio de −7 ms tirava também a pintura delas); patch em `privado/DESEMPENHO/`. Grade sem suavização: a
grade custa 1,9 ms por pintura e sem suavização 1,3 (−0,6 ms) com a tela diferente.

**Pendências:** zoom com a planta toda ~24 ms (cubetas juntas ~5, figuras ~5, grade ~2); apagar com o 3D à vista.
