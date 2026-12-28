"""AS.9h: viga mista ao longo das nervuras da laje de steel deck (D-3800 a D-3803). As contas à mão estão em cada teste; o pino, o perfil soldado e a laje
são os do exemplo publicado que valida a AS.9g (`tests/test_viga_mista_as9g.py`)."""
import math

import numpy as np
import pytest

from estructo.aco import barras as ba
from estructo.aco import viga_mista as vm
from estructo.aco.secoes import secao
from estructo.modelo import vigas_mistas as mo
from estructo.modelo.produtos_fechamento import PRODUTOS
from tests.test_viga_mista_as9g import ARTICULADA, PS, _de, _em_areas, _laje, _perfis, _verificar

PINO = 70.97                       # kN, 19,05 mm em C30 com Rg = 1,00 e Rp = 0,75: o do exemplo publicado
MF75 = PRODUTOS["MF-75"]


def _longa(**k):
    return _laje(**{"ao_longo": True, "alcance": 0.028 + 0.01905 / 2, "passo": 0.30, **k})


# --- a conta --------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("nervura, linha, rg", [(0.137, 1, 1.00), (0.137, 2, 1.00), (0.1125, 1, 1.00), (0.110, 1, 0.85), (0.110, 2, 0.70)])
def test_pino_na_nervura_paralela(nervura, linha, rg):
    """Rp = 0,75. Rg = 1,00 com bF/hF de 1,5 (112,5 mm em 75) ou mais; abaixo, 0,85 com um pino. Com dois a norma é omissa: 0,70."""
    assert vm.por_linha(_longa(nervura=nervura, linha=linha)) == pytest.approx(linha * PINO * rg, rel=1e-3)


def test_cisalhamento_da_laje_ao_lado_e_em_volta_dos_pinos():
    """14 pinos em 4 m. Ao lado da mesa: comprimida 150 × 85, corte 2 × 85 mm. Em volta do pino: (1,6·19,05) × 135 e 2 × 135 + 30,5 mm."""
    f, fcd, fctd = 14 * PINO, 30 / 1.4, 0.21 * 30 ** (2 / 3) / 1.4
    lado = (f - 0.85 * fcd * 150 * 85 / 1000) / 4, 2 * 85
    volta = (f - 0.85 * fcd * 30.48 * 135 / 1000) / 4, 2 * 135 + 30.48
    c = _de(r := _verificar(_longa()), vm.COSTURA)
    assert lado[0] / lado[1] > volta[0] / volta[1]
    assert c.solicitante == pytest.approx(lado[0], rel=1e-3) and c.resistente == pytest.approx(0.2 * 170 * fcd, rel=1e-3)
    pede = max((v - 0.6 * a * fctd) / (500 / 1.15) * 1000 / 2 for v, a in (lado, volta))
    assert 0 < pede < 0.002 * 85 * 1000 and r.costura == pytest.approx(170.0)               # governa o mínimo de 0,2 % da nervura paralela


def test_disposicoes_na_nervura_paralela():
    def falham(laje=None, **k):
        return [nome for nome, pede, tem, _item in vm.disposicoes(PS, laje or _longa(**k)) if pede > tem + 1e-9]
    assert falham() == []
    # 8 × 160 = 1.280 mm; o teto de 915 mm é só da nervura atravessada
    assert falham(passo=1.25) == [] and falham(passo=1.30) == ["Espaçamento dos pinos (máximo)"]
    assert "Espaçamento dos pinos (máximo)" in falham(_laje(passo=1.0))
    # 50 + 4 × 19,05 = 126,2 mm com dois pinos
    dois = {"linha": 2, "alcance": 0.0381 + 0.0096}
    assert "Largura da nervura" not in falham(**dois) and "Largura da nervura" in falham(**dois, nervura=0.125)
    # a face do pino a 76 mm do eixo não cabe na mesa de 150
    assert falham(alcance=0.076) == ["Mesa para os pinos da linha"]


def test_cargas_concentradas_na_biapoiada():
    """P em 3, 6 e 9 m de 12 m: M(6) = 6P, M(3) = 4,5P e V = 1,5P; flecha no meio de 19PL³/384EI."""
    cargas = [(x - 0.0005, x + 0.0005, 1000 * 40.0) for x in (3.0, 6.0, 9.0)]
    x, (m, v, w) = vm.pontos_do_vao(12.0, cargas), vm.biapoiada(12.0, cargas, 50000.0)
    assert np.interp([3.0, 6.0], x, m) == pytest.approx([180.0, 240.0], rel=1e-3) and abs(v[0]) == pytest.approx(60.0, rel=1e-4)
    assert abs(w).max() == pytest.approx(19 * 40 * 12 ** 3 / (384 * 50000), rel=1e-3)


# --- o lugar do pino na onda ----------------------------------------------------------------------------------------
def _vales(t, quantos=1, meia=0.114, chapas=None):
    return mo.nos_vales(MF75, chapas or [mo.Onda(0.0, 10.0, 0.0)], t, 0.01905, quantos, meia)


def test_pino_ao_lado_da_costura():
    """MF-75: onda de 273,3 mm com 118,3 mm planos embaixo. O eixo do pino fica de 14 + 4 + 9,5 = 27,5 a 59,2 - 13,5 = 45,6 mm da costura ou do vinco."""
    onda = 0.82 / 3
    assert 3 * onda == pytest.approx(MF75.util) and mo.baixa(MF75) == pytest.approx(0.1183, abs=1e-4)
    assert _vales(3 * onda) == pytest.approx((0.028,))                                      # na costura: ao lado dela
    assert _vales(4 * onda + 0.035) == pytest.approx((0.0,))                               # já na parte plana
    # no meio da onda alta, a parte plana está a 136,7 - 45,6 = 91,0 mm: cabe na mesa de 228 mm, não na de 152
    assert abs(_vales(3.5 * onda)[0]) == pytest.approx(0.092, abs=1.1e-3) and _vales(3.5 * onda, meia=0.076) == ()


def test_dois_pinos_um_de_cada_lado_da_costura():
    """A 4 diâmetros, 38,1 mm para cada lado: os dois entre 27,5 e 45,6 mm."""
    onda = 0.82 / 3
    assert _vales(3 * onda, 2) == pytest.approx((-0.0381, 0.0381))
    assert _vales(3.5 * onda, 2) == ()


def test_pino_na_chapa_da_area_vizinha():
    """A área acaba no eixo da viga, no meio da onda alta, e a vizinha começa ali com a costura: o pino vai para o lado dela."""
    onda = 0.82 / 3
    t = 18.5 * onda
    assert _vales(t, meia=0.076, chapas=[mo.Onda(0.0, t, 0.0)]) == ()
    assert _vales(t, meia=0.076, chapas=[mo.Onda(0.0, t, 0.0), mo.Onda(t, t + 5, t)]) == pytest.approx((0.028,))


# --- no edifício ----------------------------------------------------------------------------------------------------
def _piso(ao_contrario=False, principais="W 610 × 101,0", **v):
    """O mezanino da AS.9g com as vigas principais, ao longo das chapas, biapoiadas em 12 m e a laje 20 cm além das vigas de borda."""
    p, e = _em_areas((-0.2, 12.2, -0.2, 5.2, v))
    for viga in e.pavimentos[-1].vigas:
        if viga.perfil == "W 460 × 52,0":
            viga.perfil = principais
            viga.articulacoes = [{**a, "s": 0.0 if a["lado"] == "inicio" else 12.0} for a in ARTICULADA]
            if ao_contrario:
                viga.pontos = viga.pontos[::-1]
    return p, e


def test_dados_da_viga_ao_longo():
    """5,40 m de laje de y = -0,20: a V3 está a 200 mm da primeira costura e a 73,3 do vinco. Livre para dentro de 20 cm e do outro lado até a outra viga."""
    _p, e = _piso()
    t = {t.apoio.nome: t for t in mo.trechos(e)[0]}["V3"]
    onda = 820 / 3
    assert t.ao_longo and t.linha == 1 and t.lados == pytest.approx((0.2, 2.5)) and t.bordas == (True, False)
    # do vinco (273,3) para cá, 45,6 mm: 227,7, a 27,7 do eixo, arredondado para fora
    assert t.desvios == pytest.approx((0.028,)) and 200 + 28 >= onda - 45.65
    # 12 m a cada 30 cm, com a mesma sobra nas pontas
    assert t.quantos == 40 and np.diff(t.linhas) == pytest.approx(0.30) and t.linhas[0] + t.linhas[-1] == pytest.approx(12.0)
    laje = mo.do_vao([t], 0.0, 12.0).laje
    assert laje.ao_longo and laje.b == pytest.approx(0.2 + 1.5) and laje.alcance == pytest.approx(0.028 + 0.01905 / 2)


def test_viga_ao_longo_mista_a_mao():
    """Três secundárias em 3, 6 e 9 m; cada uma leva 3 × 5,40 m de laje, metade para cada viga principal."""
    p, e = _piso()
    v3 = _perfis(p, e)["V3"]
    perfil, menor = secao("W 610 × 101,0"), secao("W 200 × 15,0")
    chapa, concreto = 11.12 * 9.80665e-3, 25 * 0.1125
    reacao = 3 * 2.7 * (1.15 * chapa + 1.30 * (concreto + 1.0)) + 2.5 * 1.15 * 77 * menor.area
    peso = 1.15 * 77 * perfil.area
    obra = _de(v3, vm.OBRA)
    assert obra.solicitante == pytest.approx(6 * reacao + 18 * peso, rel=2e-3)

    def m(x):
        return reacao * (1.5 * x - max(0.0, x - 3)) + peso * x * (12 - x) / 2
    # do lado de lá de cada secundária a mesa está solta: 3 m entre elas, de 3 a 6 m
    cb = 12.5 * m(6) / (2.5 * m(6) + 3 * m(3.75) + 4 * m(4.5) + 3 * m(5.25))
    from estructo.aco.materiais import aco as aco_do
    assert obra.resistente == pytest.approx(ba.flexao_x(perfil, aco_do("ASTM A572 Gr. 50"), 3.0, cb).rd, rel=2e-3)
    assert _de(v3, vm.CORTANTE_OBRA).solicitante == pytest.approx(1.5 * reacao + 6 * peso, rel=2e-3)
    # 20 pinos até o meio, com C25
    pino = min(0.5 * math.sqrt(25 * 0.85 * 5600 * 5), 0.75 * 415) * math.pi * 19.05 ** 2 / 4 / 1250
    completa = min(perfil.area * 345e3 / 1.10, 0.85 * 25e3 / 1.4 * 1.7 * 0.075)
    assert _de(v3, vm.INTERACAO).resistente == pytest.approx(min(20 * pino / completa, 1.0), rel=3e-3)
    assert any("só conta com as vigas que chegam" in a for a in v3.avisos)


def test_viga_lancada_ao_contrario_da_o_mesmo():
    a, b = (_perfis(*_piso(ao_contrario=k))["V3"] for k in (False, True))
    for nome in (vm.MOMENTO, vm.OBRA, vm.CORTANTE_OBRA, vm.INTERACAO, vm.FLECHA, vm.COSTURA):
        assert _de(a, nome).solicitante == pytest.approx(_de(b, nome).solicitante, rel=1e-3)
        assert _de(a, nome).resistente == pytest.approx(_de(b, nome).resistente, rel=1e-3)


def test_sem_pinos_ao_longo_vale_o_perfil():
    p, e = _piso(conector_linha_ao_longo=0)
    t = {t.apoio.nome: t for t in mo.trechos(e)[0]}
    assert t["V3"].linhas == () and t["V6"].quantos == 18
    assert not any("mista" in v.nome for v in _perfis(p, e)["V3"].verificacoes)


def test_o_que_nao_cabe_na_mesa_avisa():
    """Três pinos a 4d pedem 2 × (76,2 + 9,5) = 171,5 mm: não cabem nos 100 do W 200 × 15,0. Ao longo, dois ficam em volta do vinco, a 73 mm do eixo
    da V3: 73 + 38 + 10 = 121 mm de meia mesa, mais que os 76 do W 460 × 52,0. A V4 está a 5.200 - 19 × 273,3 = 6,7 mm de um vinco, e lá cabem."""
    _p, e = _piso(principais="W 460 × 52,0", conector_linha=3, conector_linha_ao_longo=2)
    ts, avisos = mo.trechos(e)
    textos = [a for _id, a in avisos]
    assert any("3 pinos por nervura não cabem na mesa de V6" in a for a in textos)
    assert any("2 pinos lado a lado não cabem na mesa de V3" in a for a in textos)
    assert {t.apoio.nome: bool(t.linhas) for t in ts if t.ao_longo} == {"V3": False, "V4": True}


# --- achados da revisão ---------------------------------------------------------------------------------------------
def _viga(e, a, b, perfil="W 460 × 52,0"):
    from estructo.modelo import elementos as el
    vigas = e.pavimentos[-1].vigas
    vigas.append(el.Viga(nome=f"V{len(vigas) + 1}", pontos=[a, b], perfil=perfil,
                         articulacoes=[{"s": 0.0, "lado": "inicio", "flexao": 0.0}, {"s": math.dist(a, b), "lado": "fim", "flexao": 0.0}]))


def test_laje_de_concreto_no_fim_da_cadeia_de_vigas():
    """A V6 recebe a V8, que recebe a V9, onde se apoia uma laje de concreto: o peso dela não se separa, e a V6 volta ao perfil sozinho."""
    from estructo.modelo import elementos as el

    def v6(laje):
        p, e = _em_areas((-0.2, 6.2, -0.2, 5.2, {}))
        _viga(e, (6.0, 2.5), (9.0, 2.5))
        _viga(e, (7.5, 2.5), (7.5, 5.0))
        if laje:
            e.pavimentos[-1].lajes.append(el.Laje(nome="L1", contorno=[(7.5, 2.5), (9.0, 2.5), (9.0, 5.0), (7.5, 5.0)], espessura=0.15))
        return _perfis(p, e)["V6"]
    assert any("mista" in v.nome for v in v6(False).verificacoes)
    preso = v6(True)
    assert "laje de concreto apoiada em" in preso.sem_laje and not any("mista" in v.nome for v in preso.verificacoes)


@pytest.mark.parametrize("andar, mista", [(0, True), (-1, False)])
def test_barra_so_conta_a_laje_de_concreto_do_nivel_dela(andar, mista):
    """O piso de concreto do térreo não se apoia na barra do mezanino."""
    from estructo.modelo import barras_metalicas as bm
    from estructo.modelo import elementos as el
    from tests.test_macros_metalicas_met20d import H
    p, e = _em_areas((-0.2, 12.2, -0.2, 5.2, {}))
    pav = e.pavimentos[-1]
    pav.vigas[:] = [v for v in pav.vigas if v.nome != "V6"]
    e.barras_metalicas.append(bm.BarraMetalica(nome="B1", inicio=(6.0, 0.0, H), fim=(6.0, 5.0, H), perfil="W 200 × 15,0", funcao="Viga",
                                               articulada_inicio=True, articulada_fim=True))
    e.pavimentos[andar].lajes.append(el.Laje(nome="L1", contorno=[(3.0, 0.0), (9.0, 0.0), (9.0, 5.0), (3.0, 5.0)], espessura=0.15))
    assert any("mista" in v.nome for v in _perfis(p, e)["B1"].verificacoes) == mista


def test_pino_nao_vai_para_a_laje_vizinha_de_outro_tipo():
    """As áreas se encontram no eixo da V4, na costura da vizinha. Igual, a 28 mm para dentro dela; de MF-50 com 10 cm ou sem pinos, para cá: em t = 5,20 a
    parte plana acaba a 13,5 mm da borda, e o vinco está em 5.193,3; de 5.193,3 - 27,5 = 5.165,8 vêm 34,2 mm, arredondados para 35."""
    def v4(**outra):
        _p, e = _em_areas((-0.2, 12.2, -0.2, 5.0, {}), (-0.2, 12.2, 5.0, 10.2, outra))
        return next(t for t in mo.trechos(e)[0] if t.apoio.nome == "V4" and t.ao_longo and t.linhas)
    assert v4().desvios == pytest.approx((0.028,)) and len(v4().chapas) == 2
    for outra in ({"viga_mista": False}, {"viga_mista": False, "produto": "MF-50", "laje": 0.10}):
        t = v4(**outra)
        assert t.desvios[0] < 0 and len(t.chapas) == 1


def test_viga_quase_paralela_carrega_mas_nao_trava():
    """A 18° do eixo da viga (cosseno de 0,32 com a direção de lado), a V8 não segura a mesa: 12 m destravados."""
    from estructo.aco.materiais import aco
    p, e = _piso()
    e.pavimentos[-1].vigas[:] = [v for v in e.pavimentos[-1].vigas if v.nome not in ("V5", "V6", "V7")]
    _viga(e, (6.0, 5.0), (12.0, 3.0), "W 200 × 15,0")
    v4 = _perfis(p, e)["V4"]
    obra = _de(v4, vm.OBRA)
    solta = ba.flexao_x(secao("W 610 × 101,0"), aco("ASTM A572 Gr. 50"), 12.0, 1.0).rd
    assert solta < obra.resistente < 1.35 * solta                                        # o Cb da carga no meio do vão vai de 1,14 a 1,32


def test_viga_entre_os_dois_sentidos_fica_com_os_pinos_de_quem_a_atravessa():
    from estructo.modelo import conjuntos_metalicos as cj
    _p, e = _em_areas((-0.2, 6.0, -0.2, 5.2, {}), (6.0, 12.2, -0.2, 5.2, {"sentido": cj.VERTICAL_DA_VISTA}))
    ts = [t for t in mo.trechos(e)[0] if t.apoio.nome == "V6"]
    assert [(t.ao_longo, t.quantos, t.mista) for t in ts] == [(False, 18, True), (True, 0, False)]
    vao = mo.do_vao(ts, 0.0, 5.0)
    assert vao.motivo == "" and len(vao.linhas) == 18 and not vao.laje.ao_longo


# --- na prancha, no 3D e na tela ------------------------------------------------------------------------------------
def _doc(p, e, nome):
    from estructo.aplicacoes import metalica_desenho as md
    return next(d for d in md.documentos(e, p.criterios)[0] if d.nome == nome)


def _textos(doc):
    return [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.texto]


def test_planta_dos_pinos_com_as_vigas_ao_longo():
    p, e = _piso()
    t = _textos(_doc(p, e, "Pinos da laje de steel deck - PN1"))
    assert t.count("1x A CADA 300") == 2 and t.count("(40x)") == 2 and t.count("(18x)") == 5 and "170 pinos" in t
    juntos = " ".join(t)
    assert "Vigas ao longo das chapas: pinos na onda baixa" in juntos and "28 mm para cima em V3" in juntos and "VERIFICAR" not in juntos


def test_cortes_c_e_d_com_os_pinos():
    """Com pinos nas vigas ao longo, os cortes A, B, C, D e E chamam o pino; sem eles, C e D ficam sem."""
    def quantos(**v):
        p, e = _piso(**v)
        t = _textos(_doc(p, e, "Cortes da laje de steel deck"))
        assert any(x.startswith("CORTE C") for x in t) and any(x.startswith("CORTE D") for x in t)
        return sum('PINO ø3/4"' in x for x in t)
    assert quantos() - quantos(conector_linha_ao_longo=0) == 2


def test_pinos_no_3d_em_cima_da_viga():
    from estructo.geometria import solidos_fechamento as sf
    _p, e = _piso()
    malhas = [m for ms in sf.de_fechamentos(e).values() for m in ms if m.pinos == 40]
    ys = sorted({round(np.array(m.vertices)[:, 1].min() + np.ptp(np.array(m.vertices)[:, 1]) / 2, 4) for m in malhas})
    v4 = next(t for t in mo.trechos(e)[0] if t.apoio.nome == "V4")
    assert len(malhas) == 2 and ys == pytest.approx([0.028, 5.0 + v4.desvios[0]], abs=1e-3)


def test_parametros_na_macro_e_na_assinatura():
    from estructo.processamento import assinaturas
    p, e = _piso()
    area = e.conjuntos_metalicos[-1]
    antes = assinaturas(e, p.criterios)
    area.parametros["conector_ao_longo"] = 0.45
    assert assinaturas(e, p.criterios) != antes
