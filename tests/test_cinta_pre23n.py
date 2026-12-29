"""PRE.23n (D-4210): o aço do vento na laje sem capa: a cinta sobre as vigas, a passagem pelos pilares e a barra na ponta dos painéis."""
from __future__ import annotations

import math

import pytest
from test_diafragma_pre23i import galpao

from estructo.aplicacoes import diafragma_desenho as dgd
from estructo.desenho import documento as dd
from estructo.lajes import diafragma_armadura as da
from estructo.lajes import diafragma_cinta as dc
from estructo.lajes import diafragma_pre as dg
from estructo.modelo import alveolares as al
from estructo.modelo import comandos as cm


def _lancar(projeto, e, lajes, angulo=90.0, **criterios):
    secao = al.secao_por_medidas("LA20", 1.20, 0.20, 6, 0.15, 0.15)
    cm.Historico(projeto).executar(al.distribuir_nas_lajes(e, [x.id for x in lajes], secao, 0.0, angulo, al.CriteriosPaineis(**criterios)))


def _piso(angulo=90.0, mudar=None, **criterios):
    projeto, e, pav = galpao()
    if mudar:
        mudar(e)
    _lancar(projeto, e, pav.lajes, angulo, **criterios)
    lista = dg.verificar(projeto, e)
    (arm,) = da.do_edificio(projeto, e, lista)
    return projeto, e, lista, arm


def _textos(doc):
    return [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]


def test_ponta_do_painel_a_mao():
    """16,5 kN/m em painéis de 1,20 m: 19,8 kN por junta; 19,8/(0,6 · 434,78) · 10 = 0,759 cm², uma ø10."""
    assert dc.as_da_ponta(16.5, 1.20) == pytest.approx(0.759, abs=1e-3)


def test_cinta_do_galpao():
    """Painéis com 12 cm de entrada em vigas de 40: a cinta tem 28 cm nas vigas de apoio e 40 nas outras duas. A 90°, quatro lados de vão a vão: 3 + 3 + 1 + 1 filas. As
    filas longas vão da face de um pilar (0,20) à do outro (9,80), menos 3 cm de cada lado: 9,54 m. O aço da borda é o da verificação, porque sobram
    8,40 − 2 · 0,065 = 8,27 m entre os centros das filas, mais que z = 6,72."""
    _p, _e, lista, arm = _piso(ate=al.ENTRADA, apoio=0.12)
    assert arm.cinta and arm.capa == pytest.approx(0.20) and not arm.tela
    longas = [b for b in arm.bordas if b.a[1] == b.b[1]]
    assert len(arm.bordas) == 8 and len(longas) == 6
    assert all(b.comprimento == pytest.approx(9.54) and b.pecas == (9.54,) and b.largura == pytest.approx(0.28, abs=2e-3) for b in longas)
    assert all(b.largura == pytest.approx(0.40, abs=2e-3) for b in arm.bordas if b not in longas)
    borda = max(d.borda for d in lista)
    assert all(b.necessaria == pytest.approx(borda, rel=1e-6) and (b.n, b.phi, b.recuo) == (2, 10.0, 0.04) for b in longas)


def test_pilar_do_meio_leva_a_forca_da_borda():
    """No P2, V/(2 · 0,6 · fyd) mais o aço da borda. As barras passam a 8 cm uma da outra, em y = ±0,04, e a mais longe fica a 15 cm da fila de y = −0,11. fck 30:
    fctd = 0,7 · 0,3 · 30^(2/3)/1,4 = 1,448; fbd = 2,25 · 1,448 = 3,259; lb = 10/4 · 434,78/3,259 = 333,5 mm; traspasse 2 · 333,5 = 667, que arredonda para 0,70;
    com os 15 cm, 0,85 m. No canto, só a ligação, com lb = 0,35."""
    _p, _e, lista, arm = _piso(ate=al.ENTRADA, apoio=0.12)
    assert arm.fck == 30.0
    por_nome = {x.nome: x for x in arm.ligacoes}
    p2, p1 = por_nome["P2"], por_nome["P1"]
    borda = next(b for b in arm.bordas if b.a[1] < 0.0 and b.a[1] == b.b[1])
    v = max(abs(fy) for d in lista for i, f in d.por_pilar if i == p2.pilar_id for _fx, fy in f)
    assert p2.passa and p2.eixo == "u" and p2.necessaria == pytest.approx(v / (1.2 * 43.478) + borda.necessaria, rel=1e-3)
    assert p2.posicoes == pytest.approx((0.16, 0.24)) and p2.ancoragem == pytest.approx(0.85) and p2.comprimento == pytest.approx(2.10)
    assert not p1.passa and p1.ancoragem == pytest.approx(0.35)
    bainhas = da.bainhas([arm])[p2.pilar_id]
    assert all(b.cota == pytest.approx(4.0 - 0.10) and b.cabe for b in bainhas) and len(bainhas) == 2


def test_barras_nas_juntas_da_borda():
    """8 painéis por vão: 7 juntas, 2 pontas e 3 vãos, 42 barras. 28 − 3 = 25 cm na cinta e 35 na junta; gancho de (8 + 3) · 10 = 11 cm. De corte:
    35 + 25 + 11 − 2 · 3 · 1 + π/2 · 3 = 69,7, ou 70 cm."""
    _p, _e, lista, arm = _piso(ate=al.ENTRADA, apoio=0.12)
    v = max(d.junta for d in lista)
    assert len(arm.pontas) == 42
    for b in arm.pontas:
        assert (b.phi, b.na_junta, b.na_cinta) == (10.0, 0.35, 0.25) and b.necessaria == pytest.approx(dc.as_da_ponta(v, 1.20))
        assert math.dist(b.b, b.gancho) == pytest.approx(0.11) and b.comprimento == pytest.approx(0.70)


def test_barras_passam_sobre_as_vigas_do_meio():
    """Painéis de 10 m em fila, 7 por vão: 6 juntas. Nas duas vigas do meio, 12 barras retas, com 40 − 2 · 12 = 16 cm entre as pontas: 35 + 16 + 35 = 86. Nas duas da ponta, 12 com
    gancho."""
    arm = _piso(0.0, ate=al.ENTRADA, apoio=0.12)[3]
    retas = [b for b in arm.pontas if not b.gancho]
    assert len(retas) == 12 and len(arm.pontas) == 24
    assert all(b.na_cinta == pytest.approx(0.16) and b.comprimento == pytest.approx(0.86) for b in retas)


def test_juntas_desalinhadas():
    """Com cinta entre as pontas, cada junta leva a sua barra com gancho. Com os painéis até o eixo da viga não há cinta, e sai aviso."""
    for criterios, no_meio in (({"ate": al.ENTRADA}, 24), ({}, 0)):
        projeto, e, pav = galpao()
        _lancar(projeto, e, [pav.lajes[0], pav.lajes[2]], 0.0, **criterios)
        _lancar(projeto, e, [pav.lajes[1]], 0.0, lado=al.INICIO, **criterios)
        (arm,) = da.do_edificio(projeto, e, dg.verificar(projeto, e))
        assert len(arm.pontas) == 12 + no_meio and all(b.gancho for b in arm.pontas)
        assert any("não ancora na cinta" in a for a in arm.avisos) == (no_meio == 0)


def test_barra_nao_passa_no_pilar_nem_no_painel():
    """Toda barra da borda e todo gancho ficam na cinta; as da borda, a 3 cm do pilar."""
    from shapely.geometry import LineString, Polygon
    from shapely.ops import unary_union
    for angulo in (0.0, 90.0):
        _p, e, _lista, arm = _piso(angulo, ate=al.ENTRADA, apoio=0.15)
        pav = e.pavimentos[1]
        paineis = unary_union([Polygon(p.contorno) for x in pav.lajes for p in x.nervura.paineis])
        pilares = unary_union([Polygon([(q.x + a, q.y + b) for a, b in ((-0.2, -0.2), (0.2, -0.2), (0.2, 0.2), (-0.2, 0.2))]) for q in e.pilares])
        for b in arm.bordas:
            for i in range(b.n):
                linha = LineString([(p[0] + b.dentro[0] * i * 0.05, p[1] + b.dentro[1] * i * 0.05) for p in (b.a, b.b)])
                assert linha.distance(pilares) > 0.029 and linha.distance(paineis) > 0.029
        assert all(LineString([b.b, b.gancho]).distance(paineis) > 0.05 for b in arm.pontas if b.gancho)


def test_pilar_girado_interrompe_a_cinta():
    arm = _piso(ate=al.ENTRADA, apoio=0.12, mudar=lambda e: setattr(e.pilares[1], "angulo", 0.5))[3]
    p2 = next(x for x in arm.ligacoes if x.nome == "P2")
    assert p2.motivo and any(a.startswith("P2: ligação com o piso não detalhada") for a in arm.avisos)


def test_pi_com_a_barra_na_mesa():
    """PRE.23u: na π as barras das pontas vêm do painel (`test_ponta_pi_pre23u`)."""
    projeto, e, pav = galpao()
    for x in pav.lajes:
        x.nervura.capa = 0.0
    (arm,) = da.do_edificio(projeto, e, dg.verificar(projeto, e))
    assert arm.capa == pytest.approx(0.20) and arm.bordas and arm.pontas and all(b.peca for b in arm.pontas)


def test_planta_da_cinta():
    projeto, e, lista, arm = _piso(0.0, ate=al.ENTRADA, apoio=0.12)
    (doc,), avisos = dgd.documentos(projeto, e, lista)
    textos = _textos(doc)
    for titulo in ("CINTA: N1", "PONTA DOS PAINÉIS", "APOIO DO MEIO", "LIGAÇÃO"):
        assert any(t.startswith(titulo) for t in textos), titulo
    titulos = [o.anotacao for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto" and o.anotacao.texto.startswith(("CINTA", "PONTA DOS", "APOIO", "LIGAÇÃO N"))]
    assert titulos and all(t.altura_texto == pytest.approx(4.0) for t in titulos)
    assert not any("na capa" in t.lower() for t in textos) and "Na cinta" in textos
    ferros = [o.ferro for o in doc.objetos if o.ferro is not None]
    # uma chamada por ponta de laje, e as da borda e as ligações
    assert sum(f.quantidade for f in ferros) == len(arm.pontas) + sum(b.n for b in arm.bordas) + sum(x.n for x in arm.ligacoes)
    assert any("mais baixa que a cinta de 20 cm" in a for a in avisos)
    assert dd.caixa(doc) is not None


def test_viga_com_a_altura_da_cinta_nao_avisa():
    def altas(e):
        for v in e.pavimentos[1].vigas:
            v.capa_h, v.capa_b, v.capa_alma_h, v.capa_alma_b = 0.05, 0.40, 0.15, 0.20
    arm = _piso(ate=al.ENTRADA, apoio=0.12, mudar=altas)[3]
    assert not any("mais baixa que a cinta" in a for a in arm.avisos)


def test_bainhas_da_cinta_na_forma_do_pilar():
    from estructo.aplicacoes import ligacoes_do_pilar as ldp
    projeto, e, lista, arm = _piso(ate=al.ENTRADA, apoio=0.12)
    do_pilar, esperas = ldp.do_piso(projeto, e, {}, lista)
    p2 = next(q.id for q in e.pilares if q.nome == "P2")
    assert do_pilar[p2] == da.bainhas([arm])[p2] and not esperas


@pytest.mark.parametrize("x", [11.2, 1.2])
def test_pilares_a_menos_de_um_metro(x):
    """Um pilar a mais na viga de baixo, com 0,80 m até o vizinho: a borda não pode passar por ele sem o traspasse de 0,70 m. O vão curto fica com a barra, e o pilar que não tem
    onde emendar sai com aviso, nunca como ligação comum."""
    from estructo.modelo import elementos as el

    def mais_um(e):
        fund, pav = e.pavimentos
        q = el.Pilar("P9", x=x, y=0.0, nasce_pavimento_id=fund.id, morre_pavimento_id=pav.id, insercao=el.INSERCOES_PILAR[0], altura_fundacao=0.60)
        el.sincronizar_lances(e, q)
        for lance in q.lances:
            lance.b = lance.h = 0.40
        e.pilares.append(q)
    arm = _piso(ate=al.ENTRADA, apoio=0.12, mudar=mais_um)[3]
    baixo = sorted((min(b.a[0], b.b[0]), max(b.a[0], b.b[0])) for b in arm.bordas if b.a[1] == b.b[1] and b.a[1] < 0.0)
    assert any(s1 - s0 == pytest.approx(0.74, abs=1e-3) for s0, s1 in baixo) and len(baixo) == 4
    p9 = next(q for q in arm.ligacoes if q.nome == "P9")
    assert p9.motivo or (p9.passa and p9.ancoragem >= 0.70)
    assert not p9.motivo or any("P9" in a and "não detalhada" in a for a in arm.avisos)


def test_paineis_de_larguras_diferentes_em_frente():
    """A barra reta leva a junta do painel mais largo, venha ele antes ou depois: v · 2,40/(0,6 · fyd)."""
    projeto, e, pav = galpao()
    for x, largura in zip(pav.lajes, (1.20, 2.40, 1.20)):
        secao = al.secao_por_medidas(f"L{largura}", largura, 0.20, 6 if largura < 2 else 12, 0.15, 0.15)
        cm.Historico(projeto).executar(al.distribuir_nas_lajes(e, [x.id], secao, 0.0, 0.0, al.CriteriosPaineis(ate=al.ENTRADA, apoio=0.12)))
    lista = dg.verificar(projeto, e)
    (arm,) = da.do_edificio(projeto, e, lista)
    v = max(d.junta for d in lista)
    retas = [b for b in arm.pontas if not b.gancho]
    assert len(retas) == 6 and all(b.necessaria == pytest.approx(dc.as_da_ponta(v, 2.40)) for b in retas)
