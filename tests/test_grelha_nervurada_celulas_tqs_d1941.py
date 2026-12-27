"""D-1941 (VI.10b3h5): malha da nervurada bidirecional nas células sem fôrma como o .GRE do TQS V26 (critério
`grelha_nervurada_celulas_tqs`).

Regra medida no .GRE do 06-TIPO da OBRA-8 (FOR0008M.GRE, só na pasta privada da obra; laje L501, fôrma 61,
cubeta 47, nervura 14, h = 0,20, 484 cubetas iguais às do Estructo), célula a célula:
- toda célula sem fôrma entre as fileiras com fôrma tem uma linha no centro, retângulo (intereixo − bw) × h (seção TG23,
  0,47 × 0,20, Iy = 3,1E-4, torção Ix = It/100), de nervura a nervura; a corrida que não acaba numa fôrma segue pela
  célula fora da laje, pelo furo ou pela faixa de borda até a face (x = 22,695 vai à face do P8) e, na fileira vazia,
  até o eixo da nervura larga (y = 42,164 começa em x = 30,930);
- a fileira sem nenhuma fôrma na laje (x = 18,425/19,035, 25,745 e 30,625/31,235) não tem nervuras nem centros: uma
  nervura larga no meio do vão entre as fileiras com fôrma, de face a face das fôrmas (m·intereixo + bw: 0,75 com uma
  fileira vazia, seção 30; 1,36 com duas, seção 29);
- a nervura segue com a T em toda a laje (seção 25 até as faces, também no maciço);
- a célula da faixa de borda (fileira de ponta) só dá a linha que atravessa a faixa (x = 28,186 de 37,674 a 38,837);
- o G11 da linha do centro tem b = 0,47 (KZ 36 720 tf/m nos nós 551/731/438 = E·0,47·0,30/3,06/4).

Caso montado à mão (a laje nervurada de tests/test_grelha_nervurada.py, aumentada): vigas 20 × 50 no contorno
0 ≤ x ≤ 3,90, 0 ≤ y ≤ 2,60; fôrma C65 (intereixo 0,65, vazio 0,60 embaixo e 0,56 em cima: bw médio 0,07), capa 4,
h = 0,25. Centros das células em x, y = 0,325 + 0,65k; nervuras em 0,65k. Fôrmas em (0,975; 0,975), (1,625; 0,975),
(2,925; 0,975), (0,975; 1,625), (2,925; 1,625): a célula (1,625; 1,625) fica sem fôrma; a coluna x = 2,275 não tem
fôrma nenhuma; as colunas x = 0,325 e 3,575 e as linhas y = 0,325 e 2,275 são as faixas de borda.
Oráculos à mão:
- nervura larga em x = (1,625 + 2,925)/2 = 2,275, b = 1·0,65 + 0,07 = 0,72, retângulo 0,72 × 0,25; sem as nervuras
  x = 1,95 e 2,60;
- linha do centro x = 1,625: retângulo (0,65 − 0,07) × 0,25 = 0,58 × 0,25 (torção 1/100), de y = 1,30 (a fôrma de
  baixo) até a V2 (sobe pela faixa de borda de cima; como toda linha da malha, vai da face ao eixo da viga, y = 2,60);
  e, pela célula da faixa de borda de baixo (1,625; 0,325), do eixo da V1 (y = 0) até a fôrma, y = 0,65;
- linha do centro y = 1,625: de x = 1,30 (fôrma a oeste) até o eixo da nervura larga, x = 2,275; e as das células das
  faixas de borda da esquerda e da direita: de x = 0 a 0,65 e de 3,25 a 3,90;
- nervura x = 1,30 com a T também na faixa de borda de cima (y > 2,2, células sem fôrma dos dois lados), onde sem o
  critério ela é o retângulo maciço (divisor de torção das lajes, 1/6);
- carga total igual (a malha só redistribui).
"""
import pytest

from estructo import criterios as cr
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.modelo.formas_nervura import FormaNervura
from estructo.vigas import processamento as vp
from tests.test_grelha_pavimento import _de_tipo, _direcao, _gerar, _pilar, _pontos

pytestmark = pytest.mark.usefixtures("padroes_antes_da_d2240_modulo")   # D-2240: oráculos com os padrões de antes

VAZIOS = ((0.975, 0.975), (1.625, 0.975), (2.925, 0.975), (0.975, 1.625), (2.925, 1.625))


def _caso(ligado=True):
    ed = Edificio("Nervurada", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                          Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund, cob = ed.pavimentos
    for i, (x, y) in enumerate(((0.0, 0.0), (3.9, 0.0), (3.9, 2.6), (0.0, 2.6)), start=1):
        _pilar(ed, f"P{i}", x, y, fund, fund)
    for nome, pts in (("V1", [(0.0, 0.0), (3.9, 0.0)]), ("V2", [(0.0, 2.6), (3.9, 2.6)]),
                      ("V3", [(0.0, 0.0), (0.0, 2.6)]), ("V4", [(3.9, 0.0), (3.9, 2.6)])):
        cob.vigas.append(el.Viga(nome, b=0.20, h=0.50, pontos=pts))
    forma = FormaNervura("C65", "Teste", "bidirecional", 0.21, 0.65, 0.60, 0.56, 0.65, 0.60, 0.56)
    laje = el.Laje("L1", tipo="Nervurada", contorno=[(0.0, 0.0), (3.9, 0.0), (3.9, 2.6), (0.0, 2.6)],
                   espessura=0.25, nervura=el.NervuraLaje(forma, 0.04, 0.0, 0.0, [el.VazioLaje(c) for c in VAZIOS]))
    cob.lajes.append(laje)
    proj.criterios.append(Criterio("grelha_nervurada_celulas_tqs", 1.0 if ligado else 0.0, "edifício", ed.id))
    # D-3896 desligada: a cubeta da faixa de borda não cabe entre a face da viga e a nervura (na OBRA-8 ela cabe)
    proj.criterios.append(Criterio("grelha_nervurada_celula_inteira_na_borda", 0.0, "edifício", ed.id))
    return proj, ed, cob


@pytest.fixture(scope="module")
def grelhas(padroes_antes_da_d2240_modulo):
    saida = {}
    for ligado in (False, True):
        proj, ed, cob = _caso(ligado)
        saida[ligado] = _gerar(proj, ed, cob)
    return saida


def _barras(s, direcao, c):
    """Barras de laje da linha `c` (x = c para a direção "y"; y = c para a "x"), com (início, fim, b, forma, torção)."""
    secoes = {x.id: x for x in s.secoes}
    saida = []
    for b in _de_tipo(s, "grelha_laje"):
        (xa, ya), (xb, yb) = _pontos(s, b)
        if _direcao(s, b) != direcao:
            continue
        if direcao == "y" and abs(xa - c) < 1e-6:
            t = (min(ya, yb), max(ya, yb))
        elif direcao == "x" and abs(ya - c) < 1e-6:
            t = (min(xa, xb), max(xa, xb))
        else:
            continue
        q = secoes[b.secao_id]
        saida.append((*t, dict(q.dimensoes).get("b"), q.forma, dict(b.modificadores)["grelha"][3]))
    return sorted(saida)


def _extensao(barras):
    return round(min(b[0] for b in barras), 3), round(max(b[1] for b in barras), 3)


def test_criterio_no_catalogo_ligado_por_padrao():
    d = cr.POR_CHAVE["grelha_nervurada_celulas_tqs"]   # D-2414: ligado por padrão (antes 0)
    assert d.padrao == 1.0 and (d.minimo, d.maximo) == (0.0, 1.0)


def test_nervura_larga_na_fileira_sem_forma(grelhas):
    s = grelhas[True]
    assert s.erros == []
    larga = _barras(s, "y", 2.275)
    assert larga and all(b[3] == "Retangular" and b[2] == pytest.approx(0.72) for b in larga)
    assert all(b[4] == pytest.approx(0.01) for b in larga)
    for x in (1.95, 2.60):
        assert _barras(s, "y", x) == []
        assert _barras(grelhas[False], "y", x)          # sem o critério as nervuras ficam


def test_linhas_do_centro_da_celula_sem_forma(grelhas):
    s = grelhas[True]
    x = _barras(s, "y", 1.625)
    assert x and all(b[3] == "Retangular" and b[2] == pytest.approx(0.58) for b in x)
    assert all(b[4] == pytest.approx(0.01) for b in x)
    assert _extensao([b for b in x if b[0] > 1.0]) == (1.30, 2.60)
    assert _extensao([b for b in x if b[0] < 1.0]) == (0.0, 0.65)
    y = _barras(s, "x", 1.625)
    assert y and all(b[2] == pytest.approx(0.58) for b in y)
    assert _extensao([b for b in y if 1.0 < b[0] < 3.0]) == (1.30, 2.275)
    assert _extensao([b for b in y if b[0] < 1.0]) == (0.0, 0.65)
    assert _extensao([b for b in y if b[0] > 3.0]) == (3.25, 3.90)
    assert _barras(grelhas[False], "y", 1.625) == []


def test_nervura_segue_com_a_t_no_macico(grelhas):
    junto = [b for b in _barras(grelhas[True], "y", 1.30) if b[0] > 2.2]
    assert junto and all(b[3] != "Retangular" and b[4] == pytest.approx(0.01) for b in junto)
    antes = [b for b in _barras(grelhas[False], "y", 1.30) if b[0] > 2.2]
    assert antes and all(b[3] == "Retangular" and b[4] == pytest.approx(1 / 6) for b in antes)


def test_carga_total_nao_muda():
    totais = []
    for ligado in (False, True):
        proj, ed, cob = _caso(ligado)
        r = vp.resolver_grelha(proj, ed, cob.id)
        totais.append(sum(v[2] for c in ("PP",) for v in r.resultados[c].reacoes.values()))
    assert totais[1] == pytest.approx(totais[0], rel=1e-9)
