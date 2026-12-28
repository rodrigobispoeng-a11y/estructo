"""AS.11g: degraus em perfil U dobrado, em Z, em bandeja com concreto e em chapa xadrez. As contas de referência estão feitas à mão em cada teste."""
from __future__ import annotations

import math

import numpy as np
import pytest

from estructo.aco import conferencia_modelo
from estructo.aco import degraus_da_escada as dc
from estructo.aco import escadas as es
from estructo.aco import fabricacao as fb
from estructo.aco.conjuntos_soldados import sem_contato
from estructo.aco.materiais import aco
from estructo.geometria import pecas_de_aco as pa
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import macros_escada as me
from tests import test_escada_com_giro_as11 as giro
from tests import test_escada_metalica_as5 as reta
from tests.test_degraus_da_escada_as11c import _montada

CASOS = [(d, p) for d in (cj.DOBRADO_EM_U, cj.DOBRADO_EM_Z, cj.BANDEJA) for p in cj.PRENDER[d]]
T = 4.75


def _pecas(e, c):
    return {k: x for x in (*e.chapas_metalicas, *e.soldas_metalicas, *e.parafusos_metalicos) for k, i in c.criadas.items() if i == x.id}


@pytest.mark.parametrize("onde", ["reta", "em U", "viés"])
@pytest.mark.parametrize("degrau, prender", CASOS)
def test_tudo_encosta_e_nada_se_choca(degrau, prender, onde):
    _p, e, _c = _montada(onde, {"degrau": degrau, "prender": prender})
    assert not sem_contato(e)
    with pa.lendo(e):
        for g in e.parafusos_metalicos:
            assert min(len(q.ids) for q in pa.pegas(e, g)) >= (1 if g.chumbador else 2), g.nome
        assert not [x.nome for x in e.chapas_metalicas if pa.furos_na_borda(e, x)]
    degraus = {x.nome for x in e.chapas_metalicas if ".DG" in x.nome}
    assert not [x for x in conferencia_modelo.conferir(e) if x.tipo == "Choque" and degraus & set(x.nomes) and not any(".CB" in n for n in x.nomes)]


@pytest.mark.parametrize("degrau, prender", CASOS)
def test_ultimo_degrau_no_nivel_do_piso(degrau, prender):
    _p, e = reta._com_viga()
    reta._escada(e, degrau=degrau, prender=prender, ultimo=True)
    assert not sem_contato(e)
    if prender != cj.PARAFUSADO:                             # a chapa lateral, em todos os tipos, ainda tem um furo junto da emenda da longarina que chega em nível
        assert not [x for x in conferencia_modelo.conferir(e) if "borda" in x.texto]


def _caixa(e, chapa):
    vs = np.array([v for s in pa.solidos_da_chapa(e, chapa) for v in s.vertices])
    return vs


@pytest.mark.parametrize("degrau, embaixo, em_cima", [(cj.DOBRADO_EM_U, 75.0, 0.0), (cj.DOBRADO_EM_Z, 75.0, 40.0), (cj.BANDEJA, 44.75, 0.0)])
def test_medidas_de_fora_da_chapa_dobrada(degrau, embaixo, em_cima):
    """Do bocel à prumada do espelho seguinte, com a frente de 75 mm no U e no Z, a aba de 40 mm em cima do piso do Z e 40 mm de concreto mais a chapa na bandeja."""
    _p, e, c = _montada("reta", {"degrau": degrau, "prender": cj.SOLDADO})
    s, chapa = reta._resolvida(e, c), _pecas(e, c)["DG4"]
    g, vs = next(x for x in s.degraus if x.k == 4), _caixa(e, chapa) - np.array(s.O)
    assert (1000 * (g.z - vs[:, 2].min()), 1000 * (vs[:, 2].max() - g.z)) == (pytest.approx(embaixo, abs=0.05), pytest.approx(em_cima, abs=0.05))
    x = vs @ s.d
    assert (x.min(), x.max()) == (pytest.approx(g.x - s.bocel, abs=5e-5), pytest.approx(g.x + g.comprimento, abs=5e-5))
    assert not [k for k in c.criadas if k.startswith("DG4") and k != "DG4"]


def test_chapa_aberta_do_u():
    """Aberta: duas abas de 75 − 9,5, o piso menos 4t e dois arcos de 7,125·π/2."""
    _p, e, c = _montada("reta", {"degrau": cj.DOBRADO_EM_U, "prender": cj.SOLDADO})
    s, chapa = reta._resolvida(e, c), _pecas(e, c)["DG4"]
    ys = [1000 * y for _x, y in chapa.contorno]
    assert max(ys) - min(ys) == pytest.approx(2 * 65.5 + 1000 * (s.p + s.bocel) - 4 * T + 2 * 7.125 * math.pi / 2, abs=0.01)
    assert [d[4] for d in chapa.dobras] == [90.0, 90.0]
    assert es._atras(chapa)[0] == pytest.approx(s.p + s.bocel, abs=1e-6)


def test_concreto_da_bandeja():
    """40 mm entre as faces de dentro das abas: (p + bocel − 2t) × comprimento × 0,040; 25 kN/m³, no peso e na longarina."""
    p, e, c = _montada("reta", {"degrau": cj.BANDEJA, "prender": cj.SOLDADO})
    s, chapa = reta._resolvida(e, c), _pecas(e, c)["DG4"]
    esperado = (s.p + s.bocel - 2 * T / 1000) * s.largura * 0.040
    assert chapa.volume_de_concreto == pytest.approx(esperado, rel=1e-6)
    (solido,) = pa.concreto_da_bandeja(e, chapa)
    g, vs = next(x for x in s.degraus if x.k == 4), np.array(solido.vertices) - np.array(s.O)
    assert (vs[:, 2].min(), vs[:, 2].max()) == (pytest.approx(g.z - 0.040), pytest.approx(g.z))
    a, b, d = (np.array([solido.vertices[t[k]] for t in solido.triangulos]) for k in (0, 1, 2))
    assert np.einsum("ij,ij->i", a, np.cross(b, d)).sum() / 6 == pytest.approx(esperado, rel=1e-6)       # as faces apontam para fora
    aco_ = chapa.area * T / 1000 * 77.0
    assert me.peso([chapa]) == pytest.approx(aco_ + 25 * esperado, rel=2e-3)
    # a de aço da lista não leva o concreto
    f = fb.fabricacao(e)
    comum = f.formas_do_modelo[chapa.id]
    assert comum.peso == pytest.approx(chapa.area * T / 1000 * 7850, rel=0.01)
    ultimo = [x for k, x in _pecas(e, c).items() if k == f"DG{s.degraus[-1].k}"][0]
    assert not ultimo.dobras and ultimo.concreto == 40.0 and 0.8 * esperado < ultimo.volume_de_concreto < 1.05 * esperado


def test_bandeja_no_ifc(tmp_path):
    import ifcopenshell

    from estructo.bim.exportar_ifc import exportar_edificio
    from estructo.geometria.solidos import e_de_aco
    p, e, c = _montada("reta", {"degrau": cj.BANDEJA, "prender": cj.SOLDADO})
    assert not any(e_de_aco(x) for x in pa.concreto_da_bandeja(e, _pecas(e, c)["DG4"]))
    caminho = tmp_path / "bandeja.ifc"
    exportar_edificio(e, str(caminho), projeto=p)
    f = ifcopenshell.open(str(caminho))
    assert {m.Name: m.Category for m in f.by_type("IfcMaterial")}["Concreto"] == "concrete"
    n = len(reta._resolvida(e, c).degraus) - sum(g.patamar for g in reta._resolvida(e, c).degraus)
    assert sum(x.Name.endswith(" concreto") for x in f.by_type("IfcElement")) == n


@pytest.mark.parametrize("degrau", [cj.DE_CHAPA, cj.DOBRADO_EM_U, cj.DOBRADO_EM_Z, cj.DOBRADO])
def test_xadrez_com_o_relevo_para_cima(degrau):
    """A mesma peça da lisa, no mesmo lugar, com a face da frente para cima; 41 kg/m² na de 4,75 mm."""
    v = {"degrau": degrau, "prender": cj.SOLDADO}
    for onde in ("reta", "viés"):
        (_p, e, c), (_q, ex, cx) = _montada(onde, v), _montada(onde, {**v, "relevo": cj.COM_RELEVO})
        lisas, xadrez = _pecas(e, c), _pecas(ex, cx)
        assert set(lisas) == set(xadrez)
        pisos = [k for k in lisas if k.split(".")[-1].lstrip("DGPT").isdigit() and k.split(".")[-1][:2] in ("DG", "PT") or k == "PT"]
        assert pisos and all(xadrez[k].xadrez for k in pisos) and not any(x.xadrez for k, x in xadrez.items() if k not in pisos and hasattr(x, "xadrez"))
        for k in pisos:
            a, b = (np.array(sorted(map(tuple, np.round(_caixa(m, x), 5)))) for m, x in ((e, lisas[k]), (ex, xadrez[k])))
            assert xadrez[k].normal[2] > 0.99 and a.min(0) == pytest.approx(b.min(0), abs=2e-5) and a.max(0) == pytest.approx(b.max(0), abs=2e-5) and len(a) == len(b)
            assert a.mean(0) == pytest.approx(b.mean(0), abs=2e-3)
            assert es._atras(xadrez[k]) == pytest.approx(es._atras(lisas[k]))
        assert xadrez[pisos[0]].cheio * T / 1000 * 7850 == pytest.approx(41.0)


# ---------------------------------------------------------------------------------------------------- contas
def test_secao_da_bandeja_a_mao():
    """300 × 4,75 com duas abas de 44,75 (40 livres; b/t 8,4 < 0,45·√(200000/250) = 12,7, inteira). Áreas: 1425 e 2 × 4,75 × 40 = 380; y = (1425·2,375 + 380·24,75)/1805 = 7,085 mm;
    I = 300·4,75³/12 + 1425·4,71² + 2·4,75·40³/12 + 380·17,665² = 2679 + 31613 + 50667 + 118581 = 203540 mm⁴; W = I/(44,75 − 7,085) = 5404 mm³.
    Com o piso comprimido, dos 290,5 mm retos (b/t 61,2 > 42,1) ficam 1,31·42,14/61,16 = 0,9026 → 290,5·0,9026·(1 − 0,18·0,9026) = 219,6; área 229,1·4,75 = 1088,3; y = (1088,3·2,375 + 380·24,75)/1468,3
    = 8,166; I = 2046 + 1088,3·5,791² + 50667 + 380·16,584² = 193720; W = 193720/36,584 = 5295 mm³, o menor."""
    i, w, _passos = dc.bandeja(0.300, 0.00475, 0.040, aco("ASTM A36"))
    assert (i * 1e12, w * 1e9) == (pytest.approx(203540, rel=1e-3), pytest.approx(5295, rel=1e-3))


def test_aba_da_bandeja_esbelta():
    """Aba livre de 80 mm em chapa de 3 mm: b/t 26,67; √(σel/fy) = 1,49 · 12,73/26,67 = 0,7112 → 80 · 0,7112 · (1 − 0,22 · 0,7112) = 48,0 mm, 51,0 com a chapa. y = (900 · 1,5 + 288 · 27)/1188 = 7,68;
    I = 675 + 900 · 6,18² + 6 · 48³/12 + 288 · 19,32² = 197850 mm⁴; W = I/43,32 = 4567 mm³. O piso comprimido, com as abas inteiras, dá mais que isso."""
    assert dc.bandeja(0.300, 0.003, 0.080, aco("ASTM A36"))[1] * 1e9 == pytest.approx(4567, rel=2e-3)


def test_secao_em_z_a_mao():
    """Z de 295 com frente de 75 e aba de 40, t 4,75, por fibras e flexão oblíqua. Do piso reto de 285,5 mm (b/t 60,1; λr = 1,49·√(E/fy) = 42,1) trabalham
    √(σel/fy) = 1,31 · 42,1/60,1 = 0,9185 → 285,5 · 0,9185 · (1 − 0,18 · 0,9185) = 218,9 mm (NBR 8800:2024, 5.3.4), metade junto de cada aba."""
    t, larg, frente, aba = 4.75, 295.0, 75.0, 40.0
    fica = 218.9 / 2 + t
    # a frente livre, 70,25 mm (b/t 14,8; λr = 0,45·28,28 = 12,73): √(σel/fy) = 1,49 · 12,73/14,79 = 1,2825 → 70,25 · 1,2825 · (1 − 0,22 · 1,2825) = 64,7 mm; a de trás, 40 mm, inteira
    conta = 64.7 + t
    faixas = [(0.0, fica, -t, 0.0), (larg - fica, larg, -t, 0.0), (0.0, t, -conta, -t), (larg - t, larg, 0.0, aba)]
    ys, zs, das = [], [], []
    for y0, y1, z0, z1 in faixas:
        ny, nz = max(4, int((y1 - y0) / 0.5)), max(4, int((z1 - z0) / 0.5))
        y, z = np.meshgrid(y0 + (np.arange(ny) + 0.5) * (y1 - y0) / ny, z0 + (np.arange(nz) + 0.5) * (z1 - z0) / nz)
        ys.append(y.ravel())
        zs.append(z.ravel())
        das.append(np.full(y.size, (y1 - y0) * (z1 - z0) / y.size))
    y, z, da = map(np.concatenate, (ys, zs, das))
    y, z = y - (y @ da) / da.sum(), z - (z @ da) / da.sum()
    # deformação plana ε = a·y + b·z com My = 0 e Mx = 1
    a, b = np.linalg.solve([[y * y @ da, y * z @ da], [y * z @ da, z * z @ da]], [0.0, 1.0])
    i, w, _p = dc.degrau_dobrado(larg / 1000, t / 1000, frente / 1000, aba / 1000, aco("ASTM A36"))
    assert (w * 1e9, i * 1e12) == (pytest.approx(1 / np.abs(a * y + b * z).max(), rel=0.01), pytest.approx(1 / b, rel=0.01))


@pytest.mark.parametrize("degrau, prender", CASOS)
def test_verificacao_completa(degrau, prender):
    from estructo.aco import verificacao_edificio
    from estructo.aplicacoes import pilares_do_modelo as pdm
    p, e, c = _montada("reta", {"degrau": degrau, "prender": prender})
    r = verificacao_edificio.verificar(p, e, pdm.portico_resolvido(p, e))
    assert not [a for a in r.avisos if c.nome in a]
    do_degrau = next(q for q in r.perfis if q.nome.startswith(f"{c.nome}-DG"))
    nomes = {x.nome: x for x in do_degrau.verificacoes}
    assert {"Flexão do degrau", "Flecha do degrau"} <= set(nomes) and all(math.isfinite(x.aproveitamento) and x.aproveitamento <= 1.0 for x in do_degrau.verificacoes)
    if degrau != cj.BANDEJA or prender != cj.SOLDADO:
        return
    # a mão: peso próprio, 2,5 kN no meio do vão de 1,00 m, contra W·fy/1,10
    s, chapa = reta._resolvida(e, c), _pecas(e, c)["DG4"]
    larg = s.p + s.bocel
    proprio = chapa.area * T / 1000 * 77.0 + 25 * (larg - 0.0095) * 0.040
    w = dc.bandeja(larg, T / 1000, 0.040, aco("ASTM A36"))[1]
    assert nomes["Flexão do degrau"].aproveitamento == pytest.approx((1.25 * proprio / 8 + 1.5 * 2.5 / 4) / (w * 250e3 / 1.1), rel=0.01)


def test_u_da_o_mesmo_que_a_chapa_soldada():
    """O U dobrado tem a seção do piso com duas chapas em pé e a mesma ligação lateral."""
    from estructo.aco import verificacao_edificio
    from estructo.aplicacoes import pilares_do_modelo as pdm
    contas = []
    for degrau in (cj.DE_CHAPA, cj.DOBRADO_EM_U):
        p, e, c = _montada("reta", {"degrau": degrau, "prender": cj.PARAFUSADO})
        r = verificacao_edificio.verificar(p, e, pdm.portico_resolvido(p, e))
        contas.append({x.nome: x.aproveitamento for q in r.perfis if q.nome.startswith(f"{c.nome}-DG") for x in q.verificacoes})
    assert set(contas[0]) == set(contas[1])
    for k, x in contas[0].items():
        assert contas[1][k] == pytest.approx(x, rel=0.03), k


@pytest.mark.parametrize("v, texto", [({"degrau": cj.BANDEJA, "prender": cj.PARAFUSADO}, "não existe aqui"), ({"degrau": cj.DOBRADO_EM_Z, "prender": cj.SOLDADO, "aba": 120.0}, "encosta no degrau de cima"),
                                      ({"relevo": cj.COM_RELEVO, "espessura": 5.0}, "a chapa xadrez é de 3, 4,75, 6,3, 8, 9,5 mm"),
                                      ({"degrau": cj.BANDEJA, "prender": cj.SOLDADO, "espessura": 16.0, "concreto": 30.0}, "curta para dobrar")])
def test_recusas(v, texto):
    _p, e = reta._com_viga()
    with pytest.raises((cm.ComandoRecusado, cj.ConjuntoInvalido), match=texto):
        reta._escada(e, **v)


def test_xadrez_na_longarina_central():
    from tests.test_escada_central_as11d import _central
    e, c = _central(relevo=cj.COM_RELEVO)[-2:]
    por = _pecas(e, c)
    assert por["DG2"].xadrez and por["DG2"].normal[2] > 0.99 and not por["DG2F"].xadrez


def test_painel_mostra_o_que_vale_em_cada_tipo(qtbot):
    from estructo_ui.vista_trabalho.macros import PainelMacro
    painel = PainelMacro()
    qtbot.addWidget(painel)
    painel.abrir(cj.ESCADA)
    for degrau, valem in ((cj.BANDEJA, {"concreto"}), (cj.DOBRADO_EM_Z, {"aba", "relevo", "frente"}), (cj.DOBRADO_EM_U, {"relevo", "frente"}), (cj.DE_GRADE, {"grade", "frente"})):
        painel.campos["degrau"].definir_valor(degrau)
        painel.campos["degrau"].escolhaAlterada.emit(degrau)
        assert {k for k in ("concreto", "aba", "relevo", "frente", "grade") if not painel.campos[k].isHidden()} == valem


@pytest.mark.parametrize("degrau, prender", CASOS)
def test_a_forca_no_corrimao_passa_pelos_degraus(degrau, prender):
    """Com guarda-corpo de 1,0 kN/m preso às longarinas, com chapas e longarina mais grossas; no Z com chapa lateral, que trabalha em balanço, a lateral é de 12,5 mm."""
    p, e, c = _montada("em U", {"degrau": degrau, "prender": prender, "espessura": 6.35, "cantoneira": 'L 3" × 1/2"', "longarina": 'U 12" × 37,00', "diametro": '5/8"',
                                "t_lateral": 12.5 if degrau == cj.DOBRADO_EM_Z else 8.0})
    giro._guarda_corpo(e, c)
    r = giro._verificar(p, e)
    linhas = [x for x in r.perfis if x.nome.endswith("-corrimão")]
    pior = max((y for x in linhas for y in x.verificacoes), key=lambda y: y.aproveitamento)
    assert len(linhas) == 2 and pior.aproveitamento <= 1.0, (pior.nome, pior.aproveitamento)


@pytest.mark.parametrize("degrau", [cj.DOBRADO_EM_U, cj.DOBRADO_EM_Z])
def test_sem_a_solda_da_lateral_avisa(degrau):
    p, e, c = _montada("reta", {"degrau": degrau, "prender": cj.PARAFUSADO})
    e.soldas_metalicas = [x for x in e.soldas_metalicas if x.id != c.criadas["SDG4"]]
    assert [a for a in giro._verificar(p, e).avisos if "degrau" in a and c.nome in a]


@pytest.mark.parametrize("onde", ["reta", "viés"])
def test_a_ultima_bandeja_se_solda_por_inteiro(onde):
    """No último degrau, a chapa que fecha a bandeja antes da viga também se solda nas duas longarinas."""
    _p, e, c = _montada(onde, {"degrau": cj.BANDEJA, "prender": cj.SOLDADO})
    fecha = [i for k, i in c.criadas.items() if "DG" in k and k.endswith("R")]
    nas_longarinas = [x for x in e.soldas_metalicas if x.principal in set(c.barras.values())]
    assert fecha and all(sum(i in x.secundarias for x in nas_longarinas) == 2 for i in fecha)


@pytest.mark.parametrize("degrau", [cj.DOBRADO_EM_U, cj.DOBRADO_EM_Z, cj.BANDEJA])
def test_escada_de_dois_patamares(degrau):
    from tests.test_escada_com_giro_as11 import _mezanino
    from tests.test_escada_dois_patamares_as11e import _tres
    _p, e = _mezanino(4.5)
    c = _tres(e, degrau=degrau, prender=cj.SOLDADO)
    assert not sem_contato(e)
    degraus = {x.nome for x in e.chapas_metalicas if ".DG" in x.nome}
    assert degraus and not [x for x in conferencia_modelo.conferir(e) if x.tipo == "Choque" and degraus & set(x.nomes)]
    assert any(x.concreto for x in _pecas(e, c).values() if hasattr(x, "concreto")) == (degrau == cj.BANDEJA)


def test_volta_do_arquivo(tmp_path):
    from estructo.modelo import arquivo_provisorio as arq
    p, e, _c = _montada("reta", {"degrau": cj.BANDEJA, "prender": cj.COM_CANTONEIRAS})
    arq.salvar(p, tmp_path / "x.json")
    lido = arq.abrir(tmp_path / "x.json").edificios[0]
    assert lido.conjuntos_metalicos == e.conjuntos_metalicos and lido.chapas_metalicas == e.chapas_metalicas and any(x.concreto for x in lido.chapas_metalicas)


@pytest.mark.parametrize("fazer", ["aba", "dividir ao longo", "desdobrar", "atravessado"])
def test_bandeja_solta_da_macro_e_trabalhada(fazer):
    """Fora da macro, a chapa com outras dobras perde o concreto e o 3D continua; cortada de um lado a outro, cada pedaço fica com o seu."""
    from estructo.geometria.solidos import solidos_do_edificio
    from estructo.modelo import trabalho_em_chapas as tc
    _p, e, c = _montada("reta", {"degrau": cj.BANDEJA, "prender": cj.SOLDADO})
    chapa = _pecas(e, c)["DG4"]
    tudo, antes = chapa.volume_de_concreto, {x.id for x in e.chapas_metalicas}
    cm.aplicar(e, cm.apagar(e, [c.id]))
    xs, ys = zip(*chapa.contorno)
    x, y = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    if fazer == "aba":
        lado = max(range(len(ys)), key=lambda k: ys[k] + ys[(k + 1) % len(ys)])
        d = tc.criar_aba(e, chapa.id, lado, 0.02)
    elif fazer == "desdobrar":
        d = tc.desdobrar(e, [chapa.id])
    else:
        d = tc.dividir(e, [chapa.id], lambda _c: ((min(xs), y), (max(xs), y)) if "ao longo" in fazer else ((x, min(ys)), (x, max(ys))))
    cm.aplicar(e, d)
    solidos_do_edificio(e)
    ficou = sum(q.volume_de_concreto for q in e.chapas_metalicas if q.id == chapa.id or q.id not in antes)
    assert ficou == (pytest.approx(tudo, rel=1e-6) if fazer == "atravessado" else 0.0)


@pytest.mark.parametrize("graus", [-10.0, 8.0, 10.0])
def test_bandeja_na_longarina_em_i_com_a_viga_de_vies(graus):
    _p, e = giro._mezanino(graus=graus)
    giro._escada(e, degrau=cj.BANDEJA, prender=cj.SOLDADO, longarina="W 310 × 38,7")
    degraus = {x.nome for x in e.chapas_metalicas if ".DG" in x.nome}
    assert degraus and not [x for x in conferencia_modelo.conferir(e) if x.tipo == "Choque" and degraus & set(x.nomes)]
