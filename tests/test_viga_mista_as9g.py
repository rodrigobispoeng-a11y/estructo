"""AS.9g: viga mista de aço e concreto com conectores sob a laje de steel deck (D-3679 a D-3682).

Oráculo publicado: viga VMS de 8,0 m do trabalho final de especialização da UFMG «tp_final_esp_rev0» (repositório da UFMG, RAOA-BDAHEM), p. 37 a 40:
PS 350 × 150 × 8,0 × 6,35 de fy 350, tc = 8,5 cm e hF = 7,5 cm, C30, largura efetiva de 2,00 m, pinos de 19,05 mm. O resto é conta à mão no teste."""
import math

import numpy as np
import pytest

from estructo.aco import viga_mista as vm
from estructo.aco.materiais import Aco
from estructo.aco.secoes import secao_i

PS = secao_i(0.350, 0.150, 0.00635, 0.008)
GR350 = Aco("fy 350", 350.0, 500.0)
FYD = 350 / 1.10


def _laje(**k) -> vm.Laje:
    return vm.Laje(**{"b": 2.0, "tc": 0.085, "hf": 0.075, "fck": 30.0, "hef": 0.1225, "assimetria": 1.0, "nervura": 0.137, "d": 0.01905, "hcs": 0.135,
                      "linha": 1, "passo": 0.274, **k})


# --- contra o exemplo publicado -------------------------------------------------------------------------------------
def test_interacao_completa_contra_exemplo_publicado():
    tad = PS.area * FYD * 1e3
    assert tad == pytest.approx(1438.47, rel=1e-3)
    assert vm.concreto_inteiro(_laje()) == pytest.approx(3096.43, rel=1e-3)
    s = vm.plastica(PS, GR350, _laje(), 1e9)
    assert s.a == pytest.approx(0.0395, abs=1e-4) and s.mrd == pytest.approx(453.49, rel=1e-3)


def test_interacao_parcial_contra_exemplo_publicado():
    s = vm.plastica(PS, GR350, _laje(), 719.23)
    assert (s.a, s.yp, s.yc, s.yt) == pytest.approx((0.0197, 0.0075, 0.0038, 0.1179), abs=1.5e-4)
    assert s.cad == pytest.approx(359.62, rel=1e-3) and s.mrd == pytest.approx(357.00, rel=1e-3)


def test_conector_contra_exemplo_publicado():
    assert vm.resistencia_do_pino(0.01905, 30.0, rg=1.0, rp=0.75) == pytest.approx(70.97, rel=1e-3)
    # na nervura atravessada, Rp = 0,60; dois na mesma nervura, Rg = 0,85
    assert vm.por_linha(_laje(linha=2)) == pytest.approx(2 * 70.97 * 0.60 / 0.75 * 0.85, rel=1e-3)
    # concreto fraco e pino de 1/2": 0,5·Acs·√(fck·Ec)/1,25 não governa com C20 (126,7 mm²; Ec = 0,85·5600·√20 = 21.287 MPa)
    acs = math.pi * 12.7 ** 2 / 4
    assert vm.resistencia_do_pino(0.0127, 20.0, 1.0, 1.0) == pytest.approx(min(0.5 * acs * math.sqrt(20 * 21287.4), 415 * acs) / 1250, rel=1e-4)


def test_inercias_contra_exemplo_publicado():
    """O exemplo usa 3 × a razão modular; a largura transformada dele é 8,69 cm."""
    h = vm.homogeneizada(PS, _laje(), longa=True)
    assert 2.0 / h.razao == pytest.approx(0.0869, abs=1e-4)
    assert h.y_inferior == pytest.approx(0.3565, abs=2e-4) and h.inercia == pytest.approx(33429.86e-8, rel=2e-3)
    assert vm.inercia_efetiva(PS, h.inercia, 0.5) == pytest.approx(26271.82e-8, rel=2e-3)


# --- à mão ----------------------------------------------------------------------------------------------------------
def test_momento_plastico_por_lamelas():
    """Equilíbrio de 40.000 lamelas do perfil sem raio, com a compressão da laje dada, na mesa e na alma."""
    for c in (50.0, 400.0, 900.0, 1300.0):
        laje, s = _laje(), vm.plastica(PS, GR350, _laje(), c)
        y = (np.arange(40000) + 0.5) * 0.350 / 40000                                 # da face de cima do perfil
        da = np.where((y < 0.008) | (y > 0.342), 0.150, 0.00635) * 0.350 / 40000
        comprimidas = np.cumsum(da) <= (da.sum() - c / (FYD * 1e3)) / 2
        forca = da * FYD * 1e3 * np.where(comprimidas, -1.0, 1.0)
        a = c / (0.85 * 30 / 1.4 * 1e3 * laje.b)
        m = float((forca * y).sum()) + c * (laje.tc + laje.hf - a / 2)
        assert s.mrd == pytest.approx(m, rel=2e-3)


def test_linha_neutra_dentro_da_laje():
    """Laje grossa e viga pequena: só o concreto comprimido conta. b/n = 2,0/7,671 = 0,26072; y pela equação do 2º grau."""
    laje = _laje(tc=0.20, hf=0.0)
    h = vm.homogeneizada(PS, laje, longa=False)
    b, yg = 2.0 / h.razao, 0.20 + 0.175
    y = (-PS.area + math.sqrt(PS.area ** 2 + 2 * b * PS.area * yg)) / b
    assert y < 0.20 and h.y_inferior == pytest.approx(0.55 - y)
    assert h.inercia == pytest.approx(b * y ** 3 / 3 + PS.ix + PS.area * (yg - y) ** 2)


def test_grau_minimo_de_interacao():
    """L = 8 m, fy 350, mesas iguais: η0 = 1 − 200000/(580·350)·(0,75 − 0,03·8) = 0,4975."""
    e0 = 1 - 200000 / (580 * 350) * (0.75 - 0.24)
    assert vm.eta_minimo(350.0, 8.0, 1.0) == pytest.approx(0.85 * e0)
    assert vm.eta_minimo(350.0, 8.0, 0.8) == pytest.approx(0.4 * 0.8)            # 0,85·0,64·0,4975 = 0,27 fica abaixo de 0,4·cr
    assert vm.eta_minimo(350.0, 8.0, 0.1) == pytest.approx(0.4 * 0.7)            # cr não desce de 0,7
    assert vm.eta_minimo(350.0, 40.0, 1.0) == pytest.approx(0.85)                # vão longo: η0 não passa de 1


def test_obra_biapoiada_a_mao():
    """Carga em metade do vão de 8 m, q = 5: R = 15 e 5 kN; M máx = 15²/(2·5) = 22,5 kN·m."""
    m, v, _w = vm.biapoiada(8.0, [(0.0, 4.0, 5.0)], 1.0)
    assert m.max() == pytest.approx(22.5, rel=1e-3) and abs(v).max() == pytest.approx(15.0)
    m, v, w = vm.biapoiada(8.0, [(0.0, 8.0, 10.0)], 2.0e4)
    assert m.max() == pytest.approx(80.0) and w.max() == pytest.approx(5 * 10 * 8 ** 4 / (384 * 2.0e4), rel=1e-3)


# --- a viga inteira -------------------------------------------------------------------------------------------------
X = np.linspace(0.0, 8.0, 33)
PINOS = tuple(np.arange(1, 29) * 0.274)                       # 28 pinos, 14 em cada meio vão (o do meio é o 14,6º)


def _verificar(laje=None, pinos=PINOS, antes=8.0, depois=10.0, limite=350.0):
    """Biapoiada de 8 m com `antes` kN/m de concreto antes da cura e `depois` de sobrecarga."""
    para = X * (8.0 - X) / 2
    flecha = X * (512 - 16 * X ** 2 + X ** 3) / (24 * 200e6 * PS.ix)
    return vm.verificar(PS, GR350, laje or _laje(), 8.0, pinos, [vm.Obra(0.0, 8.0, 0.0, antes, 3.0)], X, ["C1"], np.array([para * (1.35 * antes + 1.5 * depois)]),
                        ["R1"], [vm.Rara(para * antes, para * depois, flecha * antes, flecha * depois)], 0.4, limite)


def _de(r, nome):
    return next(v for v in r.verificacoes if v.nome == nome)


def test_viga_mista_a_mao():
    r = _verificar()
    q = 0.8 * 70.97                                           # Rp = 0,60
    m = _de(r, vm.MOMENTO)
    # em cada estação, os pinos dali até o apoio mais perto: governa perto do meio, não nele
    qd, resiste = 1.35 * 8 + 1.5 * 10, {}
    for x in X[1:17]:
        resiste[x] = vm.plastica(PS, GR350, _laje(), math.floor(x / 0.274 + 1e-9) * q).mrd if x > 0.274 else 185.02
    pior = max(resiste, key=lambda x: qd * x * (8 - x) / 2 / resiste[x])
    assert m.solicitante == pytest.approx(qd * pior * (8 - pior) / 2, rel=1e-4) and m.resistente == pytest.approx(resiste[pior], rel=1e-3)
    no_meio = qd * 8 / resiste[4.0]
    eta = 14 * q / 1438.47
    assert _de(r, vm.INTERACAO).resistente == pytest.approx(eta, rel=1e-3)
    assert _de(r, vm.INTERACAO).solicitante == pytest.approx(vm.eta_minimo(350.0, 8.0, no_meio), rel=1e-3)
    obra = _de(r, vm.OBRA)
    assert obra.solicitante == pytest.approx(1.30 * (8.0 + 3.0) * 8, rel=1e-3)
    assert obra.resistente == pytest.approx(185.02, rel=3e-3)        # o do exemplo publicado: a fôrma trava, a mesa é quase compacta
    # flecha: concreto só no perfil; 40 % da sobrecarga com 3n e 60 % com n
    k = 5 * 8 ** 4 / (384 * 200e6)
    lon, cur = (vm.inercia_efetiva(PS, vm.homogeneizada(PS, _laje(), x).inercia, eta) for x in (True, False))
    total = k * (8 / PS.ix + 10 * (0.4 / lon + 0.6 / cur))
    f = _de(r, vm.FLECHA)
    assert f.solicitante == pytest.approx(1000 * total, rel=2e-3) and f.resistente == pytest.approx(8000 / 350)
    # tensão na mesa de baixo
    wa = PS.ix / 0.175

    def modulo(longa):
        h = vm.homogeneizada(PS, _laje(), longa)
        return wa + math.sqrt(eta) * (h.inercia / h.y_inferior - wa)
    sigma = 8 * 8 / wa + 80 * (0.4 / modulo(True) + 0.6 / modulo(False))
    assert _de(r, vm.TENSAO).solicitante == pytest.approx(sigma / 1e3, rel=1e-3) and _de(r, vm.TENSAO).resistente == 350.0


def test_costura_a_mao():
    """Seção d-d: (14·56,78 − 0,85·21,43·150·85/1000)/4 m por metro; concreto 0,6·(2·122,5)·0,21·30^(2/3)/1,4."""
    r = _verificar()
    v = (14 * 0.8 * 70.97 - 0.85 * 30 / 1.4 * 150 * 85 / 1000) / (4 - 0.0)
    c = _de(r, vm.COSTURA)
    assert c.solicitante == pytest.approx(v, rel=1e-3) and c.resistente == pytest.approx(0.2 * 245 * 30 / 1.4, rel=1e-3)
    falta = v - 0.6 * 245 * 0.21 * 30 ** (2 / 3) / 1.4
    assert falta < 0 and r.costura == pytest.approx(0.001 * 85 * 1000)          # mm²/m: governa o mínimo de 0,1 %


def test_poucos_pinos_nao_passam_calados():
    r = _verificar(pinos=PINOS[::4])
    assert not _de(r, vm.INTERACAO).ok
    sem = _verificar(pinos=())
    assert not _de(sem, vm.INTERACAO).ok and _de(sem, vm.MOMENTO).resistente == pytest.approx(185.02, rel=3e-3)


def test_pinos_so_de_um_lado_nao_contam():
    r = _verificar(pinos=PINOS[:14])
    assert not _de(r, vm.INTERACAO).ok


@pytest.mark.parametrize("muda, trecho", [({"hcs": 0.110}, "acima da fôrma"), ({"hcs": 0.155}, "Cobrimento"), ({"tc": 0.045, "hcs": 0.115}, "Concreto sobre"),
                                          ({"linha": 3}, "Mesa para"), ({"passo": 1.096}, "Espaçamento"), ({"nervura": 0.045}, "Largura da nervura")])
def test_disposicoes_dos_conectores(muda, trecho):
    assert not any(v.item.startswith(("L.2.6", "L.4")) and not v.ok for v in _verificar().verificacoes)
    assert any(trecho in v.nome and not v.ok for v in _verificar(_laje(**muda)).verificacoes)


def test_o_que_o_anexo_nao_cobre_aqui():
    assert vm.fora(PS, GR350, _laje()) == ""
    assert "fck" in vm.fora(PS, GR350, _laje(fck=55.0))
    assert "alma" in vm.fora(secao_i(0.8, 0.2, 0.00475, 0.0095), GR350, _laje())
    assert "perfil I" in vm.fora(secao_i(0.35, 0.15, 0.00635, 0.008, b_inf=0.25), GR350, _laje())


# --- no edifício ----------------------------------------------------------------------------------------------------
ARTICULADA = [{"s": 0.0, "lado": "inicio", "flexao": 0.0}, {"s": 5.0, "lado": "fim", "flexao": 0.0}]


def _piso(perfil="W 200 × 15,0", **v):
    """Galpão de 12 m com vigas principais em y = 0 e 5 e secundárias biapoiadas de 5 m em x = 3, 6 e 9; MF-75 de 15 cm na área de 12 × 5 m."""
    from estructo.modelo import conjuntos_metalicos as cj
    from estructo.modelo import elementos as el
    from tests.test_macros_metalicas_met20d import H, _galpao, _por
    p, e = _galpao(porticos=2)
    c = e.pavimentos[-1]
    for y in (0.0, 5.0):
        c.vigas.append(el.Viga(nome=f"V{len(c.vigas) + 1}", pontos=[(0.0, y), (12.0, y)], perfil="W 460 × 52,0"))
    for x in (3.0, 6.0, 9.0):
        c.vigas.append(el.Viga(nome=f"V{len(c.vigas) + 1}", pontos=[(x, 0.0), (x, 5.0)], perfil=perfil, articulacoes=[dict(a) for a in ARTICULADA]))
    area = _por(e, cj.AREA, [(0.0, 0.0, H), (12.0, 0.0, H), (12.0, 5.0, H), (0.0, 5.0, H)], normal=(0.0, 0.0, 1.0),
                **{"sentido": cj.HORIZONTAL_DA_VISTA, "espessura": "0,95 mm", "viga_mista": True, **v})
    return p, e, area


def _perfis(p, e):
    from tests.test_verificacao_metalica_met21 import _verificar as rodar
    return {q.nome: q for q in rodar(p, e).perfis}


def test_dados_da_viga_no_modelo():
    from estructo.modelo import vigas_mistas as mo
    _p, e, _a = _piso()
    v = {t.apoio.nome: t for t in mo.trechos(e)[0]}
    assert set(v) >= {"V5", "V6", "V7"}
    t = v["V6"]
    assert t.lados == pytest.approx((1.5, 1.5)) and (t.x0, t.x1) == pytest.approx((0.0, 5.0))
    assert t.concreto == pytest.approx(3 * 25 * 0.1125) and t.chapa == pytest.approx(3 * 11.12 * 9.80665e-3) and t.largura == pytest.approx(3.0)
    # nervuras de 82/3 = 27,33 cm a partir do canto; a do apoio não recebe pino
    n = 0.82 / 3
    assert t.linhas == pytest.approx([k * n for k in range(1, 19)])
    borda = v["V1"]
    assert sorted(borda.lados) == pytest.approx([0.0, 1.5])
    m = mo.do_vao([t], 0.0, 5.0)
    assert m.laje.b == pytest.approx(1.25) and m.laje.assimetria == pytest.approx(1.0)              # L/8 de cada lado
    assert m.laje.hef == pytest.approx(0.1125) and m.laje.nervura == pytest.approx(n - 0.119 - 0.018, abs=1e-6)


def test_uma_nervura_sim_outra_nao():
    from estructo.modelo import vigas_mistas as mo
    _p, e, _a = _piso(conector_passo=2)
    t = next(t for t in mo.trechos(e)[0] if t.apoio.nome == "V6")
    assert t.linhas == pytest.approx([2 * k * 0.82 / 3 for k in range(1, 10)]) and mo.do_vao([t], 0.0, 5.0).laje.passo == pytest.approx(2 * 0.82 / 3)


def test_a_viga_biapoiada_sai_mista_e_as_outras_dizem_por_que():
    p, e, area = _piso()
    com = _perfis(p, e)
    v6 = com["V6"]
    nomes = [v.nome for v in v6.verificacoes]
    assert {vm.MOMENTO, vm.INTERACAO, vm.OBRA, vm.TENSAO, vm.FLECHA, vm.COSTURA, "Cortante na alma"} <= set(nomes) and "Flecha" not in nomes
    m = _de(v6, vm.MOMENTO)
    # 3 m de laje: PP 1,35 (há concreto na laje? não no caso PP: 1,25), permanente e variável 1,50
    g = 3 * (25 * 0.1125 + 11.12 * 9.80665e-3 + 1.0)
    from estructo.aco.secoes import secao
    qd = 1.25 * 77 * secao("W 200 × 15,0").area + 1.5 * (g + 3 * 2.5)
    assert m.solicitante * 4 / (4 * m.x * (5 - m.x) / 25) == pytest.approx(qd * 25 / 8 * 4, rel=1e-2)
    obra = _de(v6, vm.OBRA)
    aco_ = 77 * secao("W 200 × 15,0").area + 3 * 11.12 * 9.80665e-3
    assert obra.solicitante == pytest.approx((1.15 * aco_ + 1.30 * 3 * (25 * 0.1125 + 1.0)) * 25 / 8, rel=2e-3)
    assert any("costura" in a for a in v6.avisos)
    v1 = com["V1"]                                            # na borda da laje: volta ao perfil sozinho
    assert any("não considerada: a borda da laje" in a for a in v1.avisos) and not any("mista" in v.nome for v in v1.verificacoes)
    area.parametros["viga_mista"] = False
    sem = _perfis(p, e)
    assert not any("mista" in v.nome for v in sem["V6"].verificacoes)
    assert _de(sem["V6"], "Flexão no plano da alma (Mx)").aproveitamento > m.aproveitamento


def test_viga_que_recebe_outra_so_sai_mista_se_ela_for_biapoiada():
    """Desde a AS.9h a parte de quem chega na concretagem sai pela reação dela, se for biapoiada; engastada, não se separa (D-3802)."""
    from estructo.modelo import elementos as el

    def v6(articulada):
        p, e, _a = _piso()
        e.pavimentos[-1].vigas.append(el.Viga(nome="V8", pontos=[(3.0, 2.5), (6.0, 2.5)], perfil="W 200 × 15,0", articulacoes=[
            {"s": 0.0, "lado": "inicio", "flexao": 0.0}, {"s": 3.0, "lado": "fim", "flexao": 0.0}] if articulada else []))
        return _perfis(p, e)["V6"]
    preso = v6(False)
    assert any("a parte dela na concretagem não se separa" in a for a in preso.avisos) and not any("mista" in v.nome for v in preso.verificacoes)
    p, e, _a = _piso()
    # o peso da V8 (1,5 m para cada lado) no meio do vão de 5 m
    from estructo.aco.secoes import secao
    mais = 1.15 * 77 * secao("W 200 × 15,0").area * 1.5 * 5 / 4
    assert _de(v6(True), vm.OBRA).solicitante == pytest.approx(_de(_perfis(p, e)["V6"], vm.OBRA).solicitante + mais, rel=1e-3)


def test_trocar_o_perfil_refaz_a_viga_mista():
    from estructo.aco import verificacao_edificio as ve
    from estructo.analitico import cargas, portico
    from estructo.analitico import combinacoes as cm
    p, e, _a = _piso()
    s = cargas.carregar_portico(p, e, portico.gerar(p, e))
    v = ve.Verificador(p, e, (s, cm.resolver_casos(s)))
    k = next(k for k, q in enumerate(v.pecas) if q.rotulo == "V6")
    menor, maior = v.peca(k), v.peca(k, "W 310 × 28,3")
    assert _de(maior, vm.MOMENTO).resistente > 1.5 * _de(menor, vm.MOMENTO).resistente
    assert _de(maior, vm.FLECHA).solicitante < _de(menor, vm.FLECHA).solicitante
    assert not v.nao_passa(k, "W 310 × 28,3", 1.0)


def test_os_pinos_entram_na_assinatura_so_quando_ha_viga_mista():
    from estructo.processamento import assinaturas
    p, e, area = _piso(viga_mista=False)
    antes = assinaturas(e, p.criterios)
    area.parametros["conector_linha"] = 2
    assert assinaturas(e, p.criterios) == antes
    area.parametros["viga_mista"] = True
    um = assinaturas(e, p.criterios)
    area.parametros["conector_linha"] = 1
    assert assinaturas(e, p.criterios) != um != antes


# --- no 3D, na lista, no IFC e na prancha ---------------------------------------------------------------------------
def _pinos(e, area):
    from estructo.geometria import solidos_fechamento as sf
    return [x for x in sf.de_fechamentos(e)[area.id] if x.pinos]


def test_pinos_no_3d_na_nervura_sobre_a_viga():
    _p, e, area = _piso()
    from estructo.modelo import vigas_mistas as mo
    malhas = _pinos(e, area)
    ts = mo.trechos(e)[0]
    assert sum(m.pinos for m in malhas) == sum(len(t.linhas) for t in ts) and len(malhas) == len(ts)
    m = next(m for m in malhas if abs(m.vertices[0][0] - 6.0) < 0.05 and m.pinos == 18)
    xs, ys, zs = zip(*m.vertices)
    from tests.test_macros_metalicas_met20d import H
    assert (min(xs) + max(xs)) / 2 == pytest.approx(6.0) and max(xs) - min(xs) == pytest.approx(0.0317, abs=1e-4)       # a cabeça
    assert (min(zs), max(zs)) == pytest.approx((H, H + 0.125)) and min(ys) == pytest.approx(0.82 / 3 - 0.0317 / 2, abs=1e-4)
    # volume da malha: fuste e cabeça de 16 lados, 18 vezes
    import numpy as np
    v = np.array(m.vertices)
    tri = v[np.array(m.triangulos)]
    volume = np.einsum("ij,ij->i", tri[:, 0], np.cross(tri[:, 1], tri[:, 2])).sum() / 6
    lado = 16 / 2 * math.sin(2 * math.pi / 16)
    assert volume == pytest.approx(18 * lado * ((0.01905 / 2) ** 2 * (0.125 - 0.0095) + (0.0317 / 2) ** 2 * 0.0095), rel=1e-6)


def test_dois_pinos_por_nervura_ficam_a_quatro_diametros():
    _p, e, area = _piso(conector_linha=2)
    m = next(m for m in _pinos(e, area) if m.pinos == 36 and abs(m.vertices[0][0] - 6.0) < 0.08)
    xs = [v[0] for v in m.vertices]
    assert max(xs) - min(xs) == pytest.approx(4 * 0.01905 + 0.0317, abs=1e-4)


def test_a_vista_3d_segue_a_viga_e_a_macro_vizinha():
    from types import SimpleNamespace as N

    from estructo.geometria import solidos_fechamento as sf
    _p, e, area = _piso()
    viga = e.pavimentos[-1].vigas[0]
    d = N(criados=[], apagados=[], alterados=[N(tipo="Viga", id=viga.id)])
    assert sf.afetados(e, d) == {area.id}
    area.parametros["viga_mista"] = False
    assert sf.afetados(e, d) == set() and not _pinos(e, area)


def test_lista_de_chapas_com_os_pinos():
    from estructo.modelo import fechamentos as fc
    from estructo.modelo import vigas_mistas as mo
    _p, e, _area = _piso()
    itens, _arremates, _avisos = fc.lista(e)
    pinos = [i for i in itens if i.corte == fc.CONECTOR]
    um = 7850 * math.pi / 4 * (0.01905 ** 2 * (0.125 - 0.0095) + 0.0317 ** 2 * 0.0095)
    n = sum(len(t.linhas) for t in mo.trechos(e)[0])
    assert [(i.quantidade, i.produto) for i in pinos] == [(n, 'Pino com cabeça ø3/4" × 125 mm')] and pinos[0].massa == pytest.approx(n * um)


def test_ifc_e_viewer_dizem_que_e_pino(tmp_path):
    import ifcopenshell

    from estructo.bim.exportar_ifc import exportar_edificio
    from estructo.bim.viewer.informacoes import elementos
    from estructo.geometria import solidos_fechamento as sf
    p, e, area = _piso()
    exportar_edificio(e, str(tmp_path / "piso.ifc"), projeto=p)
    ifc = ifcopenshell.open(str(tmp_path / "piso.ifc"))
    pinos = [x for x in ifc.by_type("IfcMechanicalFastener") if x.PredefinedType == "STUDSHEARCONNECTOR"]
    malhas = sf.de_fechamentos(e)[area.id]
    assert len(pinos) == len(_pinos(e, area)) and pinos[0].Name.startswith("PN1 pinos") and len(ifc.by_type("IfcCovering")) == sum(not m.pinos for m in malhas)
    chave = f"{area.id}|{malhas[0].pavimento_id}"
    q = dict(elementos(e, {chave: malhas})[chave]["grupos"][0][1])
    assert q["Pinos"].startswith(f"{sum(m.pinos for m in malhas)} (") and int(q["Chapas"]) == sum(not m.pinos for m in malhas) and "Arremates" not in q


def test_prancha_com_o_detalhe_e_o_quadro_dos_pinos():
    from estructo.aplicacoes import metalica_desenho as md
    p, e, area = _piso()
    docs, _avisos = md.documentos(e, p.criterios)
    doc = next(d for d in docs if d.nome == "Vigas mistas")
    textos = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.texto]
    assert {"VIGA MISTA TÍPICA 1", "CONECTORES DE CISALHAMENTO", "V6"} <= set(textos)
    assert any('ø3/4"' in t and "125" in t for t in textos) and "18" in textos
    area.parametros["viga_mista"] = False
    assert "Vigas mistas" not in [d.nome for d in md.documentos(e, p.criterios)[0]]


# --- relatório, Central e tela --------------------------------------------------------------------------------------
def _resultado(p, e):
    from tests.test_verificacao_metalica_met21 import _verificar as rodar
    return rodar(p, e)


def test_relatorio_e_central():
    from types import SimpleNamespace as N

    from estructo.aco import relatorio as ra
    from estructo.modelo import barras_de_aco as ba
    p, e = _em_areas((-0.2, 12.2, {}))                       # a laje passa da V1, que é ligada aos pilares
    area = e.conjuntos_metalicos[-1]
    r = _resultado(p, e)
    v6 = next(q for q in r.perfis if q.nome == "V6")
    assert v6.costura == pytest.approx(75.0) and "articuladas" in next(q for q in r.perfis if q.nome == "V1").sem_laje
    html = ra.pagina(N(projeto=p, edificio=e, resultado=N(metalicas=r)))
    assert "<h2>Vigas mistas</h2>" in html and "0,75 cm²/m" in html
    aviso, = [a for a in ra.avisos_dos_perfis(p, e, r) if a.codigo == ra.SEM_LAJE and "articuladas" in a.mensagem]
    assert "V1" in aviso.mensagem and "as pontas não estão articuladas" in aviso.mensagem and "V6" not in aviso.mensagem
    # a viga torta em relação às chapas fica sem pinos, e a Central diz antes de processar
    from estructo.modelo import elementos as el
    e.pavimentos[-1].vigas.append(el.Viga(nome="V8", pontos=[(3.5, 0.0), (5.5, 5.0)], perfil="W 200 × 15,0"))
    assert any(a.codigo == "VMX-01" and "V8" in a.mensagem for a in ba.avisos_da_central(p, e))
    area.parametros["viga_mista"] = False
    r = _resultado(p, e)
    assert "Vigas mistas" not in ra.pagina(N(projeto=p, edificio=e, resultado=N(metalicas=r)))


def test_aba_das_vigas_mistas(qapp):
    from estructo_ui.janelas.laje_mista import JanelaLajeMista
    p, e, _a = _piso()
    j = JanelaLajeMista(p, e, lambda _n: None)
    assert j.abas.tabText(1) == "Vigas mistas"
    linhas = {j.vigas.item(i, 0).text(): [j.vigas.item(i, k).text() for k in range(j.vigas.columnCount())] for i in range(j.vigas.rowCount())}
    assert linhas["V6"][1:4] == ["W 200 × 15,0", "18", '1 pino ø3/4" × 125 mm a cada 27,3 cm'] and linhas["V6"][-1] == "Não processada"
    j = JanelaLajeMista(p, e, lambda _n: None, metalicas=_resultado(p, e))
    linhas = {j.vigas.item(i, 0).text(): [j.vigas.item(i, k).text() for k in range(j.vigas.columnCount())] for i in range(j.vigas.rowCount())}
    assert linhas["V6"][-1] == "Não atende" and "Flecha" in linhas["V6"][-2] and linhas["V1"][-1].startswith("Só o perfil, não atende: ")


# --- achados da revisão ---------------------------------------------------------------------------------------------
def _area(e, x0, x1, y0=0.0, y1=5.0, **v):
    from estructo.modelo import conjuntos_metalicos as cj
    from tests.test_macros_metalicas_met20d import H, _por
    return _por(e, cj.AREA, [(x0, y0, H), (x1, y0, H), (x1, y1, H), (x0, y1, H)], normal=(0.0, 0.0, 1.0),
                **{"sentido": cj.HORIZONTAL_DA_VISTA, "espessura": "0,95 mm", "viga_mista": True, **v})


def _em_areas(*areas, **v):
    p, e, area = _piso(**v)
    e.conjuntos_metalicos.remove(area)
    for a in areas:
        _area(e, *a[:-1], **a[-1])
    return p, e


def test_a_laje_vizinha_sem_pinos_pesa_na_concretagem():
    """O concreto do outro lado também é lançado antes da cura; a largura efetiva conta só a laje com pinos."""
    p, e = _em_areas((0.0, 6.0, {}), (6.0, 12.0, {}))
    com = _perfis(p, e)["V6"]
    p, e = _em_areas((0.0, 6.0, {}), (6.0, 12.0, {"viga_mista": False}))
    sem = _perfis(p, e)["V6"]
    assert _de(sem, vm.OBRA).solicitante == pytest.approx(_de(com, vm.OBRA).solicitante, rel=1e-6)
    assert _de(sem, vm.MOMENTO).resistente < _de(com, vm.MOMENTO).resistente
    assert _de(sem, vm.FLECHA).solicitante > _de(com, vm.FLECHA).solicitante


def test_laje_de_concreto_na_viga_volta_ao_perfil():
    from estructo.modelo import elementos as el
    p, e = _em_areas((0.0, 6.0, {}))
    antes = _perfis(p, e)["V5"]
    assert antes.costura
    e.pavimentos[-1].lajes.append(el.Laje(nome="L1", contorno=[(0.0, 5.0), (3.0, 5.0), (3.0, 0.0), (0.0, 0.0)], espessura=0.10))
    v5 = _perfis(p, e)["V5"]
    assert "laje de concreto" in v5.sem_laje and not v5.costura


def test_viga_na_borda_da_laje():
    """L.1.3.7: seis diâmetros até a borda; a menos de 30 cm, laço para metade da força dos pinos."""
    p, e = _em_areas((3.0, 12.0, {}))
    v5 = _perfis(p, e)["V5"]
    assert "borda da laje" in v5.sem_laje and "11,4 cm" in v5.sem_laje
    p, e = _em_areas((2.8, 12.0, {}))
    v5 = _perfis(p, e)["V5"]
    pino = vm.resistencia_do_pino(0.01905, 25, 1.0, 0.60)
    laco = 0.5 * pino / (500 / 1.15) * 10 / (0.82 / 3)                       # cm²/m
    assert v5.costura and any("laço" in a and f"{laco:.2f} cm²/m".replace(".", ",") in a for a in v5.avisos)
    p, e = _em_areas((2.6, 12.0, {}))
    assert not any("laço" in a for a in _perfis(p, e)["V5"].avisos)
    p, e = _em_areas((0.0, 3.0, {}), (3.0, 12.0, {}))                         # a laje segue na outra área
    v5 = _perfis(p, e)["V5"]
    assert v5.costura and not any("laço" in a for a in v5.avisos)


def test_viga_lancada_ao_contrario_com_pinos_assimetricos():
    from estructo.modelo import elementos as el
    saida = []
    for volta in (False, True):
        p, e = _em_areas((0.0, 12.0, 0.0, 3.0, {}), (0.0, 12.0, 3.0, 5.0, {"conector_passo": 2}))
        # laje igual nas duas, com o passo diferente: não se junta
        assert "diferentes" in _perfis(p, e)["V6"].sem_laje
        p, e = _em_areas((0.0, 12.0, 0.0, 4.8, {}))                           # 20 cm sem laje só na ponta de cima
        v = next(v for v in e.pavimentos[-1].vigas if v.nome == "V6")
        if volta:
            v.pontos = v.pontos[::-1]
            v.articulacoes = [dict(a) for a in ARTICULADA]
        saida.append(_perfis(p, e)["V6"])
    a, b = saida
    assert isinstance(v, el.Viga) and a.costura and b.costura
    for nome in (vm.MOMENTO, vm.OBRA, vm.FLECHA, vm.TENSAO):
        assert _de(a, nome).aproveitamento == pytest.approx(_de(b, nome).aproveitamento, rel=1e-6)
    assert _de(a, vm.OBRA).x == pytest.approx(5.0 - _de(b, vm.OBRA).x, abs=0.02)


def test_duas_areas_ao_longo_da_viga_nao_repetem_pinos():
    from estructo.modelo import vigas_mistas as mo
    _p, e = _em_areas((0.0, 6.0, {}), (6.0, 12.0, {}))
    v6 = [t for t in mo.trechos(e)[0] if t.apoio.nome == "V6"]
    assert len(v6) == 2 and sum(t.quantos for t in v6) == 18


def test_a_viga_da_escada_marinheiro_fica_com_o_perfil_sozinho():
    """A flecha com quem sobe (AS.10g) só tem conta com a inércia do perfil: a viga que segura a escada não sai mista, e a vizinha sai."""
    from estructo.aco import verificacao_edificio as ve
    from estructo.aplicacoes import pilares_do_modelo as pdm
    p, e, _a = _piso()
    v = ve.Verificador(p, e, pdm.portico_resolvido(p, e))
    onde = {q.elemento.nome: k for k, q in enumerate(v.pecas) if hasattr(q.elemento, "nome")}
    v.marinheiros.elementos.add(v.pecas[onde["V6"]].elemento.id)
    presa, livre = v.peca(onde["V6"]), v.peca(onde["V7"])
    assert presa.sem_laje == "a escada marinheiro se prende na viga" and "Flecha" in [x.nome for x in presa.verificacoes]
    assert not livre.sem_laje and vm.MOMENTO in [x.nome for x in livre.verificacoes]
