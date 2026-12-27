"""K.3d5n (D-1082): malha da grelha no capitel da nervurada como o .GRE do TQS V26 (critério
`grelha_capitel_malha_tqs`). Oráculos à mão sobre o Piso 2 do edifício de teste do roteiro do CT-D4
(`tools/edificio_teste_tqs.py --parte2 --roteiro`):

- Fôrma de teste 60 × 60, nervura de 12 cm embaixo e 7 em cima (bw médio 0,095), capa 5, h = 0,30. Nervuras em
  x = 0,10 + 0,60k e y = 0,20 + 0,60k; centros das fôrmas em x = 0,40 + 0,60k e y = 0,50 + 0,60k.
- Capitel do P7 de x 3,90 a 6,10 e y 3,90 a 6,10.
  - Em x: fôrmas com centro em [3,90; 6,10): 4,0, 4,6, 5,2, 5,8; nervuras com eixo em [3,90; 6,10): 4,3, 4,9, 5,5
    (6,1 fica fora: intervalo semiaberto). Maciço de 4,0 − 0,505/2 = 3,7475 a 5,8 + 0,2525 = 6,0525, W = 2,305;
    n = 7 linhas; b = 2,305/6 = 0,38417; nas linhas da borda (4,0 e 5,8), b/2 = 0,19208.
  - Em y: fôrmas 4,1, 4,7, 5,3, 5,9; nervuras 4,4, 5,0, 5,6; maciço 3,8475 a 6,1525.
- Em volta, o Estructo deixa sem fôrma as células de centro x 4,0 a 6,4 e y 3,5 a 6,5 (`distribuir` com o capitel e
  0,05 de afastamento). As linhas dos centros (x = 4,0 … 6,4 e y = 3,5 … 6,5) correm pelas células sem fôrma, de
  nervura a nervura: x = c de 3,5 − 0,3 = 3,2 a 6,5 + 0,3 = 6,8; y = c de 4,0 − 0,3 = 3,7 a 6,4 + 0,3 = 6,7.
  No .GRE do TQS: x 4,0 a 5,8 de 3,2 a 6,8; y 4,1 a 5,9 e 3,5 / 6,5 de 3,7 a 6,7 (P8: y de 8,5 a 11,5, sem 3,5/6,5).
- Fora do maciço, a linha do centro de fôrma é o retângulo (0,60 − 0,095) × 0,30 = 0,505 × 0,30, sem torção.
- A carga total não muda (a malha só redistribui).
"""
import pytest

from estructo.modelo import Criterio
from estructo.vigas import processamento as vp
from tools.edificio_teste_tqs import projeto_teste

pytestmark = pytest.mark.usefixtures("celulas_antes_d2414_modulo")   # D-2414: oráculos sem as células sem fôrma


def _piso2(ligado):
    proj = projeto_teste(parte2=True, roteiro=True)
    ed = proj.edificios[0]
    proj.criterios.append(Criterio("grelha_capitel_malha_tqs", 1.0 if ligado else 0.0, "edifício", ed.id))
    # carga pela área real: a repartição do TQS (D-1076, padrão desde a D-2240) carrega pela largura das seções, e a
    # malha mais fina mudaria o total; aqui só a malha está em teste
    proj.criterios.append(Criterio("grelha_carga_capitel_tqs", 0.0, "edifício", ed.id))
    # D-2995: o mínimo de p·b/2 por barra maciça também soma pela largura das barras (o total passa de 1,01·p·A)
    proj.criterios.append(Criterio("grelha_resto_nervurada_minimo_tqs", False, "edifício", ed.id))
    return proj, ed, next(p for p in ed.pavimentos if p.nome == "Piso 2")


@pytest.fixture(scope="module")
def resolvidos():
    saida = {}
    for ligado in (False, True):
        proj, ed, p2 = _piso2(ligado)
        saida[ligado] = vp.resolver_grelha(proj, ed, p2.id)
    return saida


def _linhas(s):
    nos = {n.id: n for n in s.nos}
    linhas = {}
    for b in s.barras:
        if b.tipo != "grelha_laje":
            continue
        a, c = nos[b.no_i], nos[b.no_j]
        if abs(a.x - c.x) < 1e-6:
            chave, t = ("x", round(a.x, 3)), (min(a.y, c.y), max(a.y, c.y))
        elif abs(a.y - c.y) < 1e-6:
            chave, t = ("y", round(a.y, 3)), (min(a.x, c.x), max(a.x, c.x))
        else:
            continue
        linhas.setdefault(chave, []).append((t, b))
    return linhas


def _extensao(trechos, lo, hi):
    ts = [t for t, _b in trechos if t[1] > lo and t[0] < hi]
    return round(min(t[0] for t in ts), 3), round(max(t[1] for t in ts), 3)


def test_linhas_nos_centros_das_formas_do_capitel(resolvidos):
    sem, com = (_linhas(resolvidos[k].snapshot) for k in (False, True))
    for x in (4.0, 4.6, 5.2, 5.8, 6.4):
        assert ("x", x) not in sem
        assert _extensao(com[("x", x)], 2.0, 8.0) == (3.2, 6.8)
    for y in (3.5, 4.1, 4.7, 5.3, 5.9, 6.5):
        assert ("y", y) not in sem
        assert _extensao(com[("y", y)], 2.0, 8.0) == (3.7, 6.7)
    for y in (4.1, 4.7, 5.3, 5.9):                       # P8 (capitel 9,2 a 10,8): fôrmas 9,4 / 10,0 / 10,6
        assert _extensao(com[("y", y)], 8.0, 12.0) == (8.5, 11.5)
    assert not [t for t, _b in com[("y", 3.5)] if 8.0 < t[0] < 12.0]


def test_largura_e_secao_das_barras_do_capitel(resolvidos):
    s = resolvidos[True].snapshot
    secoes = {x.id: dict(x.dimensoes) for x in s.secoes}
    com = _linhas(s)
    W = 6.0525 - 3.7475
    for x, b_esperado in ((4.3, W / 6), (4.6, W / 6), (4.0, W / 12), (5.8, W / 12)):
        (b,) = [b for t, b in com[("x", x)] if t == pytest.approx((3.8, 4.1))]
        assert b.largura_tributaria == pytest.approx(b_esperado, abs=1e-6)
        assert secoes[b.secao_id]["b"] == pytest.approx(b_esperado, abs=1e-6)
        assert secoes[b.secao_id]["h"] == pytest.approx(0.30)
    (ponte,) = [b for t, b in com[("x", 4.6)] if t == pytest.approx((3.5, 3.8))]
    assert secoes[ponte.secao_id]["b"] == pytest.approx(0.60 - 0.095)
    assert dict(ponte.modificadores)["grelha"][3] == 0.0                    # sem torção (It = 0 no .GRE)


def test_carga_total_nao_muda(resolvidos):
    total = {k: sum(v[2] for v in r.resultados["Permanente"].reacoes.values()) for k, r in resolvidos.items()}
    assert not resolvidos[True].snapshot.erros
    assert total[True] == pytest.approx(total[False], rel=1e-9)
