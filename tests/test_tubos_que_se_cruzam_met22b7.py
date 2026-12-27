"""MET.22b7: dois tubos que se cruzam no mesmo plano (D-3407): um passa inteiro, rasgado, com a chapa que emenda o outro."""
import math
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "bench"))

from estructo.aco import chapa_de_no as cn  # noqa: E402
from estructo.aco import fabricacao as fb  # noqa: E402
from estructo.aco import verificacao_chapas_de_no as vc  # noqa: E402
from estructo.aco.materiais import aco  # noqa: E402
from estructo.aplicacoes import metalica_cena as mc  # noqa: E402
from estructo.aplicacoes import metalica_desenho as md  # noqa: E402
from estructo.aplicacoes import metalica_nos as mn  # noqa: E402

TUBO = "TC 88,90 × 3,00"


def _galpao():
    from capturar_met21b import galpao
    return galpao()


@pytest.fixture(scope="module")
def obra():
    p, e = _galpao()
    return p, e, fb.nos_da_fabricacao(e, p.criterios)


def _barras(e) -> dict:
    return {b.id: b for b in e.barras_metalicas}


def _eixos(e) -> dict:
    """Cada X vai do nó de baixo ao de cima, e em cima o ponto de trabalho desce do nível do pavimento à face de baixo da viga W 310, 310 mm; no pé,
    sobe ao topo da chapa de base, 75 mm (D-3751 e D-3752)."""
    return {b.id: (np.array(b.inicio) + (0, 0, 0.0 if b.inicio[2] else 0.075), np.array(b.fim) - (0, 0, 0.310)) for b in e.barras_metalicas if b.funcao == "Contraventamento"}


def _uni(q):
    return (q[1] - q[0]) / math.dist(*q)


def test_a_chapa_pela_conta_a_mao(obra):
    """TC 88,9 nos dois. Largura da chapa: 88,9 + 2·15 = 118,9 → 120 mm. Cobre 88,9 → 90 mm de cada metade. A metade começa onde a quina dela fica a 10 mm da face
    do tubo que passa: (44,45 + 10 + 44,45·|cos θ|)/sen θ, de 5 em 5 mm."""
    _p, e, t = obra
    m = _eixos(e)
    assert len(t.cruzamentos) == 4 and not t.sem_cruzamento
    for f in t.cruzamentos:
        no = f.nos[0]
        a, b = m[no.apoios[0][0]], m[no.barras[0].ident]
        u, v = (_uni(q) for q in (a, b))
        cos = abs(float(u @ v))
        para = math.ceil((44.45 + 10 + 44.45 * cos) / math.sqrt(1 - cos ** 2) / 5) * 5
        c = f.chapas["CH1"]
        assert sorted(1000 * x for x in c.medidas) == pytest.approx([120, 2 * (para + 90)])
        assert [q.inicio for q in no.barras] == [(-para, 0), (para, 0)] and [q.comprimento for q in no.barras] == [90, 90]
        # o ponto do cruzamento está nos dois eixos
        for q, d in ((a, u), (b, v)):
            assert np.linalg.norm(np.cross(np.array(c.origem) - q[0], d)) < 0.2


def test_um_tubo_sai_inteiro_com_a_chapa_e_o_outro_em_dois(obra):
    p, e, t = obra
    f = fb.fabricacao(e, p.criterios)
    assert not any("se cruzam" in a for a in f.avisos)
    pecas = [c for m in f.barras for c in m.pecas if c.funcao == "Contraventamento"]
    por_barra = {}
    for c in pecas:
        por_barra.setdefault(c.elemento_id, []).append(c)
    for x in t.cruzamentos:
        inteiro, dois = por_barra[x.nos[0].apoios[0][0]], por_barra[x.nos[0].barras[0].ident]
        assert len(inteiro) == 1 and len(inteiro[0].soldas) == 1
        assert len(dois) == 2 and not any(getattr(c, "soldas", ()) for c in dois)
        # entre as duas metades, o que a chapa atravessa
        assert sum(c.comprimento for c in dois) < 1000 * math.dist(_barras(e)[dois[0].elemento_id].inicio, _barras(e)[dois[0].elemento_id].fim)


def test_o_tubo_mais_pesado_passa_inteiro():
    p, e = _galpao()
    t = fb.nos_da_fabricacao(e, p.criterios)
    fino = _barras(e)[t.cruzamentos[0].nos[0].apoios[0][0]]
    fino.perfil = "TC 73,00 × 3,00"
    no = next(f.nos[0] for f in fb.nos_da_fabricacao(e, p.criterios).cruzamentos if fino.id in (f.nos[0].apoios[0][0], f.nos[0].barras[0].ident))
    assert no.barras[0].ident == fino.id and no.barras[0].largura == pytest.approx(73.0, abs=0.2)


def test_tubo_com_cantoneira_continua_no_aviso():
    p, e = _galpao()
    t = fb.nos_da_fabricacao(e, p.criterios)
    b = _barras(e)[t.cruzamentos[0].nos[0].barras[0].ident]
    b.perfil = 'L 2.1/2" × 1/4"'
    t = fb.nos_da_fabricacao(e, p.criterios)
    assert len(t.cruzamentos) == 3 and b.nome in t.sem_cruzamento


def test_o_detalhe_do_cruzamento_no_quadro(obra):
    p, e, _t = obra
    ns = [n for n in mc.nos(md.montar(e, p.criterios).cena) if n.tipo == mc.CRUZAMENTO]
    assert len(ns) == 4 and all(n.em_tubo and len(n.vigas) == 2 and len(n.chapas) == 1 for n in ns)
    linhas = mn.linhas_do_quadro(mn.tipos(ns))
    assert [q[1] for q in linhas] == ["2", "2"] and all(q[3:] == ["Cruzamento do X", TUBO, f"2x {TUBO}", "Solda de obra"] for q in linhas)


def test_a_conta_do_rasgo():
    """TC 88,9 × 3: A = π·(88,9 − 3)·3 = 809,6 mm². Dois rasgos de 9,5 + 3 mm na parede de 3 mm: An = 809,6 − 75 = 734,6 mm². fy = 250 e fu = 400 MPa: tração
    734,6·400/1,35 = 217,7 kN e compressão 734,6·250/1,10 = 167,0 kN."""
    a = aco("ASTM A36")
    area = math.pi * 85.9 * 3
    t, c = vc.rasgado(cn.Tubo(area, 3.0, 28.3, 3.0, a), 9.5, 100.0, 80.0)
    assert (a.fy, a.fu) == (250, 400)
    assert t.rd == pytest.approx(217.7, abs=0.1) and c.rd == pytest.approx(167.0, abs=0.1)
    assert (t.sd, c.sd) == (100.0, 80.0)


def test_onde_a_chapa_sai_do_tubo(obra):
    """A 44,45 mm do eixo do tubo que passa, nas duas bordas da chapa: no meio dela, a 44,45/sen θ do cruzamento."""
    _p, e, t = obra
    m = _eixos(e)
    f = t.cruzamentos[0]
    no = f.nos[0]
    u, v = (_uni(q) for q in (m[no.apoios[0][0]], m[no.barras[0].ident]))
    (x0, y0), (x1, y1) = vc.apoio_no_tubo(no, [(1000 * x, 1000 * y) for x, y in f.chapas["CH1"].contorno], 1.0)
    assert (x0 + x1) / 2 == pytest.approx(44.45 / float(np.linalg.norm(np.cross(u, v))), abs=0.05)
    assert abs(y1 - y0) == pytest.approx(120, abs=0.1)
    assert math.dist((x0, y0), (x1, y1)) == pytest.approx(120 / float(np.linalg.norm(np.cross(u, v))), abs=0.2)


def test_o_cruzamento_entra_na_verificacao(obra):
    from estructo.aco import verificacao_edificio as ve
    from estructo.aplicacoes.pilares_do_modelo import portico_resolvido
    p, e, t = obra
    r = ve.verificar(p, e, portico_resolvido(p, e, "teste"))
    cs = [c for c in r.chapas if "no cruzamento com" in c.nome]
    assert len(cs) == 4
    for c in cs:
        titulos = " ".join(v.nome for v in c.verificacoes)
        assert "Seção rasgada do tubo" in titulos and "no rasgo" in titulos and "Solda do tubo na chapa" in titulos
        assert all(0 < v.aproveitamento < 1 for v in c.verificacoes)
        assert max(v.solicitante for v in c.verificacoes) >= 45.0 - 1e-6                 # NBR 8800, 6.1.5.2


def test_o_tubo_cortado_mantem_os_lados():
    from estructo.geometria import vista_de_solidos as vs
    circulo = [(44 * math.cos(k * math.pi / 12), 44 * math.sin(k * math.pi / 12)) for k in range(24)]
    c = vs._fatia(vs.prisma(circulo, 0.0, 1000.0), np.array((0.0, 0.0, 400.0)), np.array((0.0, 0.0, -1.0)), False)[0]
    lados = [x for x in vs.vista([c], (1, 0, 0), (0, 0, 1)) if abs(x.a[0] - x.b[0]) < 0.1]
    assert sorted(round(x.a[0]) for x in lados) == [-44, 44]
    assert all(abs(abs(x.a[1] - x.b[1]) - 400) < 2 for x in lados)
