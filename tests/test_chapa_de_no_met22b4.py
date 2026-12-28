"""MET.22b4: a chapa de nó do contraventamento, mais curta e verificada (NBR 8800:2024, 6.5; D-3403 e D-3404). Contas à mão em cada teste."""
import math
import sys
from pathlib import Path

import pytest

from estructo.aco import chapa_de_no as cn
from estructo.aco import relatorio as rl
from estructo.aco import verificacao_edificio as ve
from estructo.aco import verificacao_chapas_de_no as vc
from estructo.aco import fabricacao as fb
from estructo.aco import ligacoes as lg
from estructo.aco.materiais import aco

sys.path.insert(0, str(Path(__file__).parents[1] / "tools" / "bench"))
from capturar_met21b import galpao  # noqa: E402

A36 = aco("ASTM A36")                    # fy 250, fu 400 MPa
TUBO = cn.Tubo(1067.0, 4.0, 88.9 / math.pi, 5.0, A36)        # 88,9 × 4,0
NO_MEIO = cn.Ponta((150.0, 200.0), (0.0, 1.0), 100.0, 80.0, tubo=TUBO)


def _chapa(largura=300.0, apoios=None, altura=300.0):
    c = ((0.0, 0.0), (largura, 0.0), (largura, altura), (0.0, altura))
    return cn.Chapa(c, 10.0, A36, apoios or ((c[0], c[1]),), 5.0)


def test_flambagem_na_secao_de_whitmore():
    """Largura: 80 + 2·100·tan 30° = 195,47 mm. L = 200 mm até a borda soldada, uma só (K = 1,2). r = 10/√12 = 2,887; KL/r = 240/2,887 = 83,14;
    λ0 = 83,14/π·√(250/200000) = 0,9356; χ = 0,658^0,8753 = 0,6932; N = 0,6932·195,47·10·250/1,10 = 307,97 kN."""
    assert (A36.fy, A36.fu) == (250, 400)
    x = cn.flambagem(_chapa(), NO_MEIO, 100.0)
    assert {p.simbolo: p.valor for p in x.passos}["Largura de Whitmore"] == pytest.approx(195.47, abs=0.01)
    assert x.rd == pytest.approx(307.97, abs=0.1)


def test_flambagem_presa_em_duas_bordas_e_peca_curta():
    """Com a borda da esquerda também soldada, K = 1,0: KL/r = 69,28, λ0 = 0,7797, χ = 0,658^0,6079 = 0,7753 → 344,4 kN. A 20 mm da solda,
    KL/r = 1,2·20/2,887 = 8,3 ≤ 25 e a chapa escoa: 195,47·10·250/1,10 = 444,25 kN."""
    a = ((0.0, 0.0), (300.0, 0.0))
    b = ((0.0, 300.0), (0.0, 0.0))
    assert cn.flambagem(_chapa(apoios=(a, b)), NO_MEIO, 1.0).rd == pytest.approx(344.4, abs=0.2)
    perto = cn.Ponta((150.0, 20.0), (0.0, 1.0), 100.0, 80.0, tubo=TUBO)
    assert cn.flambagem(_chapa(), perto, 1.0).rd == pytest.approx(444.25, abs=0.1)


def test_whitmore_nao_passa_da_borda_da_chapa():
    """Chapa de 120 mm: a tração é a de 120·10·250/1,10 = 272,7 kN."""
    p = cn.Ponta((60.0, 200.0), (0.0, 1.0), 100.0, 80.0, tubo=TUBO)
    assert cn.tracao(_chapa(120.0), p, 1.0).rd == pytest.approx(272.7, abs=0.1)


def test_tubo_rasgado():
    """Quatro cordões de 100 mm, perna 5 (garganta 3,5355): 0,6·485·400·3,5355/1,35 = 304,8 kN. Parede: 0,6·250·4·100·4/1,10 = 218,2 kN.
    Seção: An = 1067 − 2·4·13 = 963 mm²; ec = 88,9/π = 28,30; Ct = (1 + 0,2830^3,2)^−10 = 0,8398; 0,8398·963·400/1,35 = 239,6 kN.
    Rasgamento da chapa, com o γa2 na soma (6.5.6): (0,6·250·2000 + 400·80·10)/1,35 = (300 + 320)/1,35 = 459,3 kN."""
    x = {c.titulo: c for c in cn.da_barra(_chapa(), NO_MEIO, 50.0, 80.0)}
    assert x["Solda do tubo na chapa"].rd == pytest.approx(304.8, abs=0.1) and x["Solda do tubo na chapa"].sd == 80
    assert x["Parede do tubo junto da solda"].rd == pytest.approx(218.2, abs=0.1)
    assert x["Seção rasgada do tubo"].rd == pytest.approx(239.6, abs=0.2) and x["Seção rasgada do tubo"].sd == 50
    assert x["Rasgamento da chapa junto do tubo"].rd == pytest.approx(459.3, abs=0.1)


def test_dois_parafusos_na_aba():
    """Aba de 5 mm, furos de 21 a 60 mm um do outro, 35 da ponta e 30 da borda. Anv = (35 + 60 − 1,5·23)·5 = 302,5; Agv = 475; Ant = (30 − 11,5)·5
    = 92,5 mm²; (0,6·400·302,5 = 72,6 ou 0,6·250·475 = 71,25) + 400·92,5 = 37,0 → 108,25/1,35 = 80,2 kN. A seção de Whitmore, 2·60·tan 30° = 69,28 mm, perde um
    furo: 462,8 mm² contra 0,85·692,8 = 588,9; min(692,8·250/1,10; 462,8·400/1,35) = 137,1 kN.
    Barra L 60 × 60 × 5: área 575, centro a (300·2,5 + 275·32,5)/575 = 16,85 mm; Ct = 1 − 16,85/60 = 0,719, maior que 300/575; An = 575 − 23·5 = 460 mm²;
    0,719·460·400/1,35 = 98,0 kN."""
    q = cn.Parafusada(5.0, 30.0, 35.0, 60.0, 19.05, 21.0, lg.classe("ASTM A325"), A36, 575.0, 300.0, 16.85)
    p = cn.Ponta((150.0, 200.0), (0.0, 1.0), 60.0, 0.0, 2, parafusada=q)
    x = {c.titulo: c for c in cn.da_barra(_chapa(), p, 40.0, 10.0)}
    assert x["Rasgamento da aba"].rd == pytest.approx(80.2, abs=0.1)
    assert x["Tração na chapa de nó"].rd == pytest.approx(137.1, abs=0.1)
    assert x["Seção líquida da barra"].rd == pytest.approx(98.0, abs=0.1)
    assert x["Cisalhamento no parafuso"].sd == x["Pressão de contato no furo"].sd == 20                 # 40 kN em dois


def test_solda_excentrica_numa_linha():
    """200 mm de solda, 10 kN de través a 50 mm do meio: 10/200 + 6·10·50/200² = 0,125 kN/mm. Dois filetes de 5: 2·3,5355·0,6·485/1,35 = 1524 N/mm."""
    c = _chapa(200.0)
    (solda, k), (chapa, _k) = cn.nos_apoios(c, [[[0.0, 1.0]], [[0.0, 10.0]]], [(150.0, 80.0)])
    assert k == 1 and solda.sd == pytest.approx(0.125) and solda.rd == pytest.approx(1.524, abs=0.001)
    assert chapa.sd == pytest.approx(0.125) and chapa.rd == pytest.approx(10 * 250 / 1.10 / 1000)


def test_solda_em_duas_bordas():
    """Um L de 100 + 100 mm: centro em (25; 25) e J = 2·100³/12 + 2·100·(25² + 25²) = 416 667 mm³. 10 kN na horizontal em y = 65: M = −400 kN·mm.
    Na ponta (0; 100): x = 10/200 + 400·75/416 667 = 0,122; y = 400·25/416 667 = 0,024 → 0,1243 kN/mm."""
    c = _chapa(apoios=(((0.0, 0.0), (100.0, 0.0)), ((0.0, 0.0), (0.0, 100.0))))
    (solda, _k), _chapa_junto = cn.nos_apoios(c, [[[10.0, 0.0]]], [(200.0, 65.0)])
    assert solda.sd == pytest.approx(0.1243, abs=1e-4)


def test_chapa_no_recorte():
    """Um L com o braço de 100 mm de altura saindo do canto do recorte em (60; 100): 10 kN na horizontal 20 mm abaixo do meio do braço. N/A = 10 000/(100·10) = 10 MPa e
    6·10 000·20/(10·100²) = 12: 22 MPa na seção de pé, a menor. A que desce para a solda não corta o caminho da força. De través, 10 kN a 200 mm do canto pedem mais na
    seção a 100°, de 101,54 mm e meio em x = 51,18: 1 736/1 015,4 + 6·10 000·208,82/(10·101,54²) = 1,71 + 121,52 = 123,2 (120 na de pé). O retângulo não tem recorte."""
    cs = ((0.0, 0.0), (60.0, 0.0), (60.0, 100.0), (300.0, 100.0), (300.0, 200.0), (0.0, 200.0))
    c = _chapa(apoios=(((0.0, 0.0), (0.0, 200.0)), ((0.0, 0.0), (60.0, 0.0))))
    c = cn.Chapa(cs, c.t, c.aco, c.apoios, c.perna)
    x, k = cn.no_recorte(c, [[[1.0, 0.0]], [[10.0, 0.0]]], [(260.0, 130.0)])
    assert k == 1 and x.sd == pytest.approx(22.0) and x.rd == pytest.approx(250 / 1.10)
    de_traves, _k = cn.no_recorte(c, [[[0.0, 10.0]]], [(260.0, 150.0)])
    assert de_traves.sd == pytest.approx(123.2, abs=0.1)
    assert cn.no_recorte(_chapa(), [[[10.0, 0.0]]], [(150.0, 200.0)]) is None


# --- no edifício -----------------------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def obra():
    from estructo.aplicacoes.pilares_do_modelo import portico_resolvido
    p, e = galpao()
    return p, e, portico_resolvido(p, e, "teste")


def test_chapa_mais_curta_com_o_no_no_eixo_da_viga(obra):
    """A diagonal que chega por baixo aponta para o eixo da W 310 e não para o topo: a maior chapa passou de 88 para 59 cm. Com a solda e as folgas da
    MET.22b11, 53 cm; e, com o ponto de trabalho junto da viga (D-3751), 25."""
    from estructo.modelo import Criterio
    p, e, _r = obra

    def maior(criterios):
        t = fb.nos_da_fabricacao(e, criterios)
        return max(max(f.chapas[n.chave].medidas) for f in t.contraventamentos for n in f.nos)
    assert maior([*p.criterios, Criterio("metalicas_detalhe_ponto_de_trabalho", "No eixo da viga", "edifício", e.id)]) == pytest.approx(0.53, abs=0.02)
    assert maior(p.criterios) == pytest.approx(0.25)


def test_solda_nos_dois_perfis(obra):
    p, e, _r = obra
    t = fb.nos_da_fabricacao(e, p.criterios)
    for f in t.contraventamentos:                            # no pé, o segundo apoio é a chapa de base
        for n in f.nos:
            onde = vc.apoios_da_chapa(n, tuple((1000 * x, 1000 * y) for x, y in f.chapas[n.chave].contorno))
            assert {i for i, _s in onde} == {i for i, _g, _f in n.apoios}
            assert all(s.lados == "Dois lados" for s in f.soldas.values())


def test_as_duas_diagonais_do_mesmo_no_num_detalhe_so(obra):
    """A de cima, no nível +4,00, e a de baixo, na face de baixo da W 310 × 38,7, a 310 mm: um «DET.», com o eixo de cada uma no ponto dela."""
    from estructo.aplicacoes import metalica_cena as mc
    from estructo.aplicacoes import metalica_desenho as md
    p, e, _r = obra
    ns = [n for n in mc.nos(md.montar(e, p.criterios).cena) if n.tipo == mc.DE_BARRA and len(n.vigas) == 2]
    assert len(ns) == 4
    for n in ns:
        zs = sorted(mc.no_eixo_do_apoio(n.apoio, v, sum(b.meio for b in n.dos(v)) / len(n.dos(v)), n.dos(v)[0].d)[2] for v in n.vigas)
        assert zs == pytest.approx([3690, 4000], abs=1)


def test_cada_chapa_com_a_forca_da_barra(obra):
    """A compressão da chapa é a maior da diagonal no pórtico, na proporção que leva a maior força dela à mínima de 45 kN (NBR 8800, 6.1.5.2)."""
    p, e, port = obra
    v = ve.Verificador(p, e, port)
    r = v.resultado()
    assert {c.perfil for c in r.chapas} == {"Ch 220 × 145 × 9,5", "Ch 190 × 150 × 9,5", "Ch 250 × 185 × 9,5", "Ch 360 × 120 × 9,5",
                                           "Ch 410 × 120 × 9,5"}          # as da prancha
    assert r.chapas and all(c.ok and c.tipo == vc.TIPO for c in r.chapas)
    for c in r.chapas:
        k = next(k for k, q in enumerate(v.pecas) if q.elemento.id == c.elemento_id)
        forcas = v._esforcos(k)[..., 0]
        assert abs(forcas).max() < 45
        n = -float(forcas.min()) * 45 / abs(forcas).max()
        assert next(x for x in c.verificacoes if x.nome.startswith("Flambagem")).solicitante == pytest.approx(n)
    assert not any(a.codigo == rl.CHAPA for a in rl.avisos_dos_perfis(p, e, r))


def test_pontas_sem_chapa_sao_ditas(obra, monkeypatch):
    """Se a chapa bate no chumbador, B12, B13, B16 e B17 ficam sem ela no pé do pilar."""
    from estructo.aco import base_do_no as bn
    p, e, port = obra
    assert not any("sem a verificação da chapa de nó" in a for a in ve.verificar(p, e, port).avisos)
    monkeypatch.setattr(bn, "bate", lambda *_a: True)
    r = ve.verificar(p, e, port)
    assert any("sem a verificação da chapa de nó" in a and "B12, B13, B16, B17" in a for a in r.avisos)


def test_viga_por_vao_a_chapa_vai_na_do_lado_da_barra():
    """Com a V1 do mezanino em duas vigas, uma por vão, a chapa da diagonal se solda na que sai do pilar para o lado dela, e não na outra."""
    from estructo.modelo import elementos as el
    p, e = galpao()
    m = e.pavimentos[1]
    va, vb = (el.Viga(nome=n, pontos=[a, b], perfil="W 310 × 38,7") for n, a, b in (("VA", (0.0, 0.0), (6.0, 0.0)), ("VB", (6.0, 0.0), (12.0, 0.0))))
    m.vigas[0] = va
    m.vigas.append(vb)
    t = fb.nos_da_fabricacao(e, p.criterios)
    das_barras = {b.id for b in e.barras_metalicas if b.nome in ("B12", "B13", "B14", "B15")}
    vistas = 0
    for f in t.contraventamentos:
        for n in f.nos:
            if n.barras[0].ident in das_barras and any(i in (va.id, vb.id) for i, _g, _f in n.apoios):
                vistas += 1
                assert va.id in [i for i, _g, _f in n.apoios]            # os contraventamentos ficam no vão de 0 a 6 m
                assert not any(vb.id == i for i, _g, _f in n.apoios)
    assert vistas == 4                                                   # B12 e B13 por baixo, B14 e B15 por cima


@pytest.mark.parametrize("perfil, altura", [("W 310 × 38,7", 310), ("W 610 × 101,0", 603)])
def test_barra_de_baixo_para_sob_a_viga_de_qualquer_altura(perfil, altura):
    """A viga vai do nível 4,00 m para baixo: a chapa de B12 e B13 começa na face de baixo dela e se solda nela."""
    from estructo.modelo import elementos as el
    p, e = galpao()
    e.pavimentos[1].vigas[0] = el.Viga(nome="V1", pontos=[(0.0, 0.0), (12.0, 0.0)], perfil=perfil)
    v1 = e.pavimentos[1].vigas[0].id
    t = fb.nos_da_fabricacao(e, p.criterios)
    de_baixo = {b.id for b in e.barras_metalicas if b.nome in ("B12", "B13")}
    chapas = [(f.chapas[n.chave], n) for f in t.contraventamentos for n in f.nos if n.barras[0].ident in de_baixo and n.barras[0].ponta == 1]
    assert len(chapas) == 2
    for c, n in chapas:
        assert v1 in [i for i, _g, _f in n.apoios]
        assert max(c.ponto(x, y)[2] for x, y in c.contorno) == pytest.approx(4.0 - altura / 1000, abs=0.002)


def test_chapa_que_nao_cabe_na_viga_sai_no_aviso(monkeypatch):
    from estructo.aco import nos_tipicos as nt
    p, e = galpao()
    assert not any("só no pilar" in a for a in fb.fabricacao(e, p.criterios).avisos)
    antes = nt._Montagem._chapa
    monkeypatch.setattr(nt._Montagem, "_chapa", lambda s, apoio, g, vigas, *r: "não cabe" if vigas else antes(s, apoio, g, vigas, *r))
    assert any(a.startswith("chapa de nó soldada só no pilar") and "B14" in a for a in fb.fabricacao(e, p.criterios).avisos)


def test_tirante_tambem_se_verifica():
    from estructo.aplicacoes.pilares_do_modelo import portico_resolvido
    p, e = galpao()
    for b in e.barras_metalicas:
        if b.funcao == "Contraventamento":
            b.funcao = "Tirante"
    assert len(ve.verificar(p, e, portico_resolvido(p, e, "teste")).chapas) == 16 + 4                 # as das pontas e as dos cruzamentos (MET.22b7)


def test_chapa_que_nao_atende_vai_para_a_central(obra, monkeypatch):
    p, e, port = obra
    antes = ve.Verificador._esforcos
    monkeypatch.setattr(ve.Verificador, "_esforcos", lambda s, k, *a, **q: antes(s, k, *a, **q) * (100 if s.pecas[k].tipo == "Contraventamento" else 1))
    r = ve.verificar(p, e, port)
    ruins = [c for c in r.chapas if not c.ok]
    avisos = [a for a in rl.avisos_dos_perfis(p, e, r) if a.codigo == rl.CHAPA]
    assert ruins and len(avisos) == len(ruins)
    assert ruins[0].nome in avisos[0].mensagem and "chapa(s) de nó não atende(m)" in rl.mensagem(r)


def test_resultado_gravado_antes_das_chapas_abre(obra):
    p, e, port = obra
    r = ve.verificar(p, e, port)
    del r.chapas
    assert not any(a.codigo == rl.CHAPA for a in rl.avisos_dos_perfis(p, e, r)) and rl.mensagem(r)
