"""MET.25m: a ponta da mesa da mísula em bisel, no modelo, na solda, na fabricação e no CNC (D-4001), com as contas à mão.

Chapa de prova: 200 × 100 × 10 mm, com o lado de x = 0 a 20°: as faces andam 5·tan 20° = 1,8199 mm em relação ao meio da espessura.
Mísula da MET.25k: viga W 310 × 38,7, pilar HP 250 × 62,0, mesa 165 × 9,5 a descer 195 mm em 700 (15,57°).
"""
from __future__ import annotations

import json
import math
from dataclasses import asdict

import numpy as np
import pytest
from test_joelho_e_cumeeira_as4h import chapa, fazer, lgm, portico
from test_reforco_da_alma_met25g import FILETE
from test_soldas_do_modelo_met25b import _no_portico
from test_solda_da_misula_met25k import ALFA, _com_misula, _verificar
from test_topo_e_misula_met25i import _conta

from estructo.aco import conjuntos_soldados as cs
from estructo.aco import fabricacao as fb
from estructo.aco import numeracao as nm
from estructo.aco import ponta_inclinada as pi
from estructo.aplicacoes import exportar_cnc as ex
from estructo.aplicacoes import metalica_conjuntos as mj
from estructo.aplicacoes import soldas_do_modelo as sm
from estructo.geometria import ligacoes_metalicas as gl
from estructo.geometria import pecas_de_aco as pa
from estructo.modelo import comandos as cm
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo.arquivo_provisorio import _construir

ANDA = 5 * math.tan(math.radians(20.0)) / 1000            # m
RET = [(0.0, 0.0), (0.2, 0.0), (0.2, 0.1), (0.0, 0.1)]


def _prova(graus: float = 20.0, **k) -> ps.ChapaMetalica:
    return ps.ChapaMetalica("CB", contorno=list(RET), espessura=10.0, biseis=[(3, graus)] if graus else [], **k)


def _em_bisel(c, alfa: float = ALFA) -> None:
    """A mesa da MET.25k com o lado do apoio rente à face do pilar."""
    lado = next(k for k, (a, b) in enumerate(zip(c.contorno, [*c.contorno[1:], c.contorno[0]])) if a[0] == b[0] == 0.0)
    n = np.array(c.normal)
    c.biseis = [(lado, math.degrees(alfa) * (1 if n[0] > 0 else -1))]


# --- a chapa ------------------------------------------------------------------------------------------------------------
def test_as_duas_faces_e_o_volume():
    c = _prova()
    atras, frente = c.nas_faces
    assert atras == [(pytest.approx(ANDA), 0.0), (0.2, 0.0), (0.2, 0.1), (pytest.approx(ANDA), pytest.approx(0.1))]
    assert [p[0] for p in frente] == pytest.approx([-ANDA, 0.2, 0.2, -ANDA])
    assert (c.area, list(ps._erros_da_chapa(c))) == (pytest.approx(0.02), [])
    q = pa.da_chapa(c)
    # a borda: normal a 20° do plano da chapa
    borda = q.faces[2 + 3]
    n = np.cross(borda[1] - borda[0], borda[2] - borda[1])
    assert abs(n / np.linalg.norm(n) @ np.array(c.normal)) == pytest.approx(math.sin(math.radians(20.0)))


def test_o_solido_do_3d_e_fechado_e_tem_o_volume_do_meio():
    g = portico()
    c = _prova()
    g.e.chapas_metalicas.append(c)
    s, = pa.solidos_da_chapa(g.e, c)
    v = np.array(s.vertices)
    volume = sum(float(np.dot(v[a], np.cross(v[b], v[d]))) for a, b, d in s.triangulos) / 6
    assert abs(volume) == pytest.approx(0.2 * 0.1 * 0.01, rel=1e-6) and s.volume_exato == pytest.approx(0.0002)
    assert v[:, 0].min() == pytest.approx(-ANDA)


def test_bisel_em_canto_que_nao_e_reto():
    """Triângulo 100 × 100: o cateto de x = 0 anda 1,82 mm e a ponta dele na hipotenusa sobe o mesmo tanto."""
    c = ps.ChapaMetalica(contorno=[(0.0, 0.0), (0.1, 0.0), (0.0, 0.1)], espessura=10.0, biseis=[(2, 20.0)])
    assert c.nas_faces[1][2] == pytest.approx((-ANDA, 0.1 + ANDA)) and c.nas_faces[1][1] == (0.1, 0.0)


@pytest.mark.parametrize("biseis, motivo", [
    ([(4, 20.0)], "não existe"), ([(3, 61.0)], "não existe"), ([(3, 0.0)], "não existe"), ([(3, 20.0), (3, 10.0)], "repetido"), ([(3, float("nan"))], "não existe")])
def test_bisel_invalido_nao_entra(biseis, motivo):
    c = _prova(0)
    c.biseis = biseis
    assert motivo in dict(ps._erros_da_chapa(c))["biseis"]


def test_bisel_nao_corta_furo_nem_lado_sem_canto():
    c = _prova(furos=[(0.012, 0.05, 21.0)])               # a 1,5 mm da borda, que recua 1,8
    assert "furo" in dict(ps._erros_da_chapa(c))["biseis"]
    c = ps.ChapaMetalica(contorno=[(0.0, 0.0), (0.2, 0.0), (0.2, 0.1), (0.0, 0.1), (0.0, 0.05)], biseis=[(3, 20.0)])
    assert "canto" in dict(ps._erros_da_chapa(c))["biseis"]


def test_vai_e_volta_do_arquivo_e_o_antigo_sem_bisel():
    c = _prova()
    ler = lambda d: ps.construir_chapa(json.loads(json.dumps(d)), lambda k, x, _n: _construir(k, x, "chapa"))  # noqa: E731
    assert ler(asdict(c)) == c
    antiga = asdict(_prova(0))
    del antiga["biseis"]
    assert ler(antiga).biseis == []


def test_no_espelho_a_borda_fica_no_lugar():
    """Espelhada em x, cada canto de cada face vai para −x; a frente passa a ser o outro lado."""
    c = _prova(u=(1.0, 0.0, 0.0), v=(0.0, 1.0, 0.0))
    antes = np.vstack(pa.da_chapa(c).faces[:2]) * (-1.0, 1.0, 1.0)
    ps.transformar_em_planta(c, lambda p: (-p[0], p[1]))
    depois = np.vstack(pa.da_chapa(c).faces[:2])
    assert sorted(map(tuple, np.round(antes, 6) + 0.0)) == sorted(map(tuple, np.round(depois, 6) + 0.0))


# --- a solda ------------------------------------------------------------------------------------------------------------
def test_filete_dos_dois_lados_sem_fresta():
    """N e M como na MET.25k. De dentro 165 − 8, de fora 165; o filete de fora é o do diedro de 105,57°, com a perna inteira."""
    g, b, _p, c, s, _n = _com_misula()
    no_esquadro = _conta(_verificar(g, s, (100.0, 0.0, 0.0), 90.0, b), "Metal da solda")
    _em_bisel(c)
    x = _verificar(g, s, (100.0, 0.0, 0.0), 90.0, b)
    solda = _conta(x, "Metal da solda")
    a = 8 * math.cos(math.radians(45) + ALFA / 2)
    assert x.comprimento == pytest.approx(322, abs=0.1) and solda.rd == pytest.approx(0.6 * 485 * a / 1.35, rel=2e-3)
    assert solda.sd == pytest.approx(no_esquadro.sd, rel=1e-6)                       # a força é a mesma; só a resistência muda
    assert solda.rd / no_esquadro.rd == pytest.approx(8 / (8 - 9.5 * math.tan(ALFA)), rel=2e-3)
    assert x.situacao == sm.ATENDE and not any("esquadro" in t for t in x.avisos)


def test_chapa_grossa_em_bisel_solda_dos_dois_lados():
    """Com 19 mm, no esquadro só vale o cordão de dentro (fresta de 5,3 mm); em bisel valem os dois."""
    g, b, _p, c, s, _n = _com_misula(t=19.0)
    antes = _verificar(g, s, b=b)
    _em_bisel(c)
    x = _verificar(g, s, b=b)
    assert (antes.comprimento, x.comprimento) == (pytest.approx(157, abs=0.1), pytest.approx(322, abs=0.1))
    assert _conta(antes, "Metal da solda").rd == pytest.approx(8 * FILETE)


def test_penetracao_total_e_ordem_das_pecas():
    g, b, p, c, s, _n = _com_misula(tipo=ps.TOTAL)
    _em_bisel(c)
    antes = _verificar(g, s, b=b)
    s.principal, s.secundarias = c.id, [p.id]
    depois = _verificar(g, s, b=b)
    assert antes.situacao == sm.ATENDE
    assert [(q.titulo, q.sd, q.rd) for q in depois.conferencias] == [(q.titulo, pytest.approx(q.sd), pytest.approx(q.rd)) for q in antes.conferencias]


def test_bisel_no_angulo_errado_nao_e_contato():
    """A 5° do ângulo da face, nem a borda encosta inteira nem a quina é a do corte no esquadro."""
    g, _b, p, c, _s, _n = _com_misula()
    _em_bisel(c, ALFA + math.radians(5.0))
    pilar = pa.prismas(g.e, {p.id})[0]
    assert pi.regioes(pilar, pa.da_chapa(c)) == []


# --- a macro ------------------------------------------------------------------------------------------------------------
MISULA = {"espessura": 16.0, "misula": lgm.MISULA_EMBAIXO, "misula_h": 300.0, "misula_l": 900.0, "misula_b": 165.0, "misula_tf": 9.5, "misula_tw": 6.3}


def test_a_mesa_do_joelho_encosta_inteira_na_chapa():
    """A face da chapa de ligação fica em x = 0,155 + 0,016 = 0,171. No esquadro só uma quina chega lá; em bisel, as quatro."""
    na_face = {}
    for bisel in (False, True):
        g = portico()
        x, = fazer(g, lgm.JOELHO, g.C1, g.V1, **MISULA, misula_bisel=bisel)
        c = chapa(g, x, "MM1")
        xs = np.vstack(pa.da_chapa(c).faces[:2])[:, 0]
        na_face[bisel] = int((np.abs(xs - 0.171) < 2e-5).sum())
        assert xs.min() > 0.171 - 2e-5 and cs.sem_contato(g.e) == []
        assert len(c.biseis) == int(bisel)                                          # a outra ponta, na viga, fica no esquadro
        s = next(s for s in g.e.soldas_metalicas if c.id in s.secundarias and x.criadas["CH"] == s.principal)
        v = _no_portico(g).uma(s, c.id)
        assert v.comprimento == pytest.approx(165 + 165 - 6.3 if bisel else 165 - 6.3, abs=0.1)
    assert na_face == {False: 2, True: 4}


def test_desligado_a_ligacao_sai_como_antes():
    assert lgm.padroes(lgm.JOELHO)["misula_bisel"] is False and lgm.padroes(lgm.CUMEEIRA)["misula_bisel"] is False


@pytest.mark.parametrize("onde", [lgm.MISULA_EMBAIXO, lgm.MISULA_EM_CIMA, lgm.MISULA_DOIS])
def test_cumeeira_em_bisel_dos_dois_lados(onde):
    """No plano x = 10 as chapas se encostam: as mesas acabam a 16 mm dele, com a borda toda."""
    g = portico()
    x, = fazer(g, lgm.CUMEEIRA, g.V1, g.V2, **{**MISULA, "misula": onde}, misula_bisel=True)
    mesas = [chapa(g, x, k) for k in x.criadas if k.startswith("MM")]
    assert len(mesas) == (4 if onde == lgm.MISULA_DOIS else 2) and cs.sem_contato(g.e) == []
    for c in mesas:
        xs = np.sort(np.abs(np.vstack(pa.da_chapa(c).faces[:2])[:, 0] - 10.0))
        assert xs[:4] == pytest.approx([0.016] * 4, abs=3e-5) and len(c.biseis) == 1 and xs[4] > 0.5


# --- a fabricação -------------------------------------------------------------------------------------------------------
def test_a_marca_o_peso_e_a_assinatura():
    """De fora, 201,8 × 100; o peso é o do volume, 200 × 100 × 10. Virada, é a mesma peça; com o bisel ao contrário, também, vista pela outra face."""
    g = portico()
    a, reta = cs.chapa_exata(g.e, _prova()), cs.chapa_exata(g.e, _prova(0))
    assert (a.largura, a.altura) == (pytest.approx(201.8), 100.0) and a.peso == pytest.approx(200 * 100 * 10 * 7.85e-6, rel=5e-4)
    assert cs.chapa_exata(g.e, _prova(-20.0)) == a
    assert reta.biseis == () and nm.da_chapa(reta) == ("CH", 200.0, 100.0, 10.0, "ASTM A36", (), (), reta.contorno, (), ())
    assert nm.da_chapa(a)[-1] == ("biseis", a.biseis)


def test_o_furo_diz_de_que_lado_esta_o_bisel():
    """Com um furo fora do meio, o bisel numa face e o bisel na outra são peças diferentes: a furação não se vira junto."""
    g = portico()
    uma, outra = (cs.chapa_exata(g.e, _prova(k, furos=[(0.05, 0.03, 21.0)])) for k in (20.0, -20.0))
    assert uma != outra
    espelho = _prova(-20.0, furos=[(0.05, 0.07, 21.0)])   # virada em volta do eixo x: y vai a 100 − y e as faces trocam
    assert cs.chapa_exata(g.e, espelho) == uma


def test_o_texto_e_a_linha_na_prancha():
    a = cs.chapa_exata(portico().e, _prova())
    (p, q, tira, texto, na_frente), = mj._biseis(a)
    assert tira == pytest.approx(10 * math.tan(math.radians(20.0))) and texto.startswith("Bisel 3,6 × 10 (20°)") and na_frente is ("oposta" not in texto)
    fora = min(abs(p[0] - x) for x in (0.0, a.largura)) if abs(p[0] - q[0]) < 1e-6 else min(abs(p[1] - y) for y in (0.0, a.altura))
    assert fora == pytest.approx(tira, abs=0.06)


@pytest.mark.parametrize("soldada", [False, True])
def test_o_nc_da_chapa_leva_o_chanfro(soldada):
    """Um lado só chanfrado, com o ângulo do bisel, na chapa solta e na mísula. O ângulo sai medido no contorno de 0,1 em 0,1 mm: ±0,5°."""
    g = portico()
    if soldada:
        x, = fazer(g, lgm.JOELHO, g.C1, g.V1, **MISULA, misula_bisel=True)
        c = chapa(g, x, "MM1")
    else:
        c = _prova()
        g.e.chapas_metalicas.append(c)
    forma = cs.chapa_exata(g.e, c)
    com = [q for q in ex.linhas(g.e) if q.chapa and q.peca is not None and any(any(k.chanfro) for y in q.peca.contornos for k in y.pontos)]
    assert len(com) == 1 and com[0].avisos == [] and com[0].peca.comprimento == pytest.approx(forma.largura, abs=0.06)
    chanfro, = (k.chanfro for y in com[0].peca.contornos for k in y.pontos[:-1] if any(k.chanfro))
    assert abs(chanfro[0]) == pytest.approx(abs(c.biseis[0][1]), abs=0.5)


def test_o_ifc_leva_o_corpo_com_o_bisel(tmp_path):
    """O IFC grava a malha do 3D: a borda anda 1,82 mm para fora numa face."""
    import ifcopenshell

    from estructo.bim import exportar_ifc
    g = portico()
    g.e.chapas_metalicas.append(_prova(origem=(30.0, 0.0, 1.0)))
    exportar_ifc.exportar_edificio(g.e, tmp_path / "x.ifc", g.projeto)
    f = ifcopenshell.open(str(tmp_path / "x.ifc"))
    xs = [p[0] for q in f.by_type("IfcCartesianPointList3D") for p in q.CoordList]
    assert any(abs(v - (30.0 - ANDA)) < 1e-5 for v in xs) and any(abs(v - (30.0 + ANDA)) < 1e-5 for v in xs)


# --- o que a revisão achou ----------------------------------------------------------------------------------------------
def _dos_conjuntos(e):
    """As assinaturas dos conjuntos soldados, com que a obra numerada se confere."""
    guardadas, original = [], cs.Montagem.marcar

    def marcar(self, marca):
        guardadas.extend(nm.assinatura(x.chave) for x in self.soldados)
        return original(self, marca)
    cs.Montagem.marcar = marcar
    try:
        fb.fabricacao(e, ())
    finally:
        cs.Montagem.marcar = original
    return set(guardadas)


def test_o_conjunto_sem_bisel_guarda_a_assinatura_de_antes():
    """A do pilar é a que o programa dava antes do bisel e da AS.7 (medida na main 0b4e0ddb). A da viga de cobertura já tinha
    mudado na MET.9m, que a vira com os suportes das terças para cima; o texto das chapas dela é o de antes: a obra já numerada não pode aparecer como mudada. O bisel, por pequeno que seja, muda a da viga."""
    g = portico()
    x, = fazer(g, lgm.JOELHO, g.C1, g.V1, **MISULA)
    antes = _dos_conjuntos(g.e)
    assert antes == {"6f120ac34d469902", "9c9d38cd19004e70"}
    chapa(g, x, "MM1").biseis = [(3, 1.0)]
    assert len(_dos_conjuntos(g.e) & antes) == 1
    chapa(g, x, "MM1").biseis = []
    chapa(g, x, "MM1").bordas = [(3, 45.0, 2.0, ps.CHANFRO_NA_FRENTE)]                # o chanfro de solda da AS.7 também
    assert len(_dos_conjuntos(g.e) & antes) == 1


def test_aplicar_propriedades_nao_leva_o_bisel():
    assert not {"biseis", "contorno"} & set(cm.campos_copiaveis("ChapaMetalica", _prova())) and "espessura" in cm.campos_copiaveis("ChapaMetalica", _prova())


def test_bisel_pequeno_tambem_vai_ao_nc():
    """3° em 25 mm: 1,3 mm no total e 0,66 além do meio, que a leitura do corpo não toma por chanfro."""
    g = portico()
    c = _prova(3.0)
    c.espessura = 25.0
    g.e.chapas_metalicas.append(c)
    p, = (q.peca for q in ex.linhas(g.e) if q.chapa and "× 25" in q.descricao and "200,7" in q.descricao)
    chanfro, = (k.chanfro for y in p.contornos for k in y.pontos[:-1] if any(k.chanfro))
    assert abs(chanfro[0]) == pytest.approx(3.0, abs=0.25)


def test_mesa_ingreme_fica_no_esquadro_e_avisa():
    """Mísula de 900 por 500 mm: a mesa desce mais de 45°."""
    g = portico(H=8.0)
    x = lgm.LigacaoMetalica("JO1", lgm.JOELHO, [g.V1.id, g.C1.id], {**lgm.padroes(lgm.JOELHO), **MISULA, "uniao": lgm.SOLDADA, "misula_h": 900.0, "misula_l": 500.0, "misula_bisel": True})
    feito = gl.gerar(g.e, x)
    assert any("ficou no esquadro" in t for t in feito.avisos) and all(not c.biseis for c in feito.chapas.values())
