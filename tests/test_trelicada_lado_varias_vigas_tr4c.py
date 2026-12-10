"""TR.4c (10/12/2026, D-1440): o lado da treliçada sobre DUAS vigas em seguida (e um pilar entre elas) é apoio, não
borda livre. Obras reais: FERNANDO Superior L202 (lado y1 sobre V221 + P7 + V222, as vigotas apoiam nele) e OBRA-2
02-COBERTURA L112 (lado y1 sobre V126 + V127). O painel pegava só a viga que mais cobria o lado e recusava a laje com
«o lado y1 não está todo sobre uma viga (borda livre fica para a L.7c)». O TQS detalha as duas com as vigotas de face a
face (TREFER do FERNANDO: VT202A/B/C de 441 a 445 cm; TREFER.LST da OBRA-2: VT112A ×16 de 366 cm).

Oráculos à mão no próprio teste: o comprimento da vigota (vão livre de face a face + apoio de 10 cm em cada viga,
D-1393) e, com vigas rígidas, a vigota biapoiada M = q·i·l²/8 (como `test_trelicada_recortada_tr2`).
"""
from __future__ import annotations

import pytest

from estructo.lajes import painel as pn
from estructo.modelo import elementos as el


def _laje(com_pilar: bool, carga: float = 4.0, falta: str = ""):
    """Treliçada 6 × 4 (vigotas em y, ângulo 90°) sobre vigas rígidas de 20 cm. O lado y1 (y = 4) é feito de V3a de
    x = 0 a 2,8 e V3b de 3,2 (com pilar 40 × 20 entre elas, `com_pilar`) ou de 3,0 (sem folga) a 6."""
    from estructo.modelo import Edificio, Pavimento, Projeto
    from estructo.modelo.formas_nervura import FormaNervura
    from test_grelha_pavimento import _pilar
    ed = Edificio("Lado em duas vigas", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                                     Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund, tipo = ed.pavimentos
    meio = (2.8, 3.2) if com_pilar else (3.0, 3.0)
    for i, (x, y) in enumerate(((0, 0), (6, 0), (6, 4), (0, 4)), start=1):
        _pilar(ed, f"P{i}", float(x), float(y), fund, fund)
    if com_pilar:
        _pilar(ed, "P5", 3.0, 4.0, fund, tipo, b=0.40, h=0.20)
    vigas = (("V1", [(0.0, 0.0), (6.0, 0.0)]), ("V2", [(0.0, 0.0), (0.0, 4.0)]), ("V4", [(6.0, 0.0), (6.0, 4.0)]),
             ("V3a", [(0.0, 4.0), (meio[0], 4.0)]), ("V3b", [(meio[1], 4.0), (6.0, 4.0)]))
    for nome, pts in vigas:
        if nome != falta:
            tipo.vigas.append(el.Viga(nome, b=0.20, h=3.0, pontos=pts, sem_peso_proprio=True))
    forma = FormaNervura("TR12", "Teste", "unidirecional", 0.12, 0.42, 0.30, 0.33)
    contorno = [(0, 0), (6, 0), (6, 4)] + ([(meio[1], 4), (meio[0], 4)] if com_pilar else [(3, 4)]) + [(0, 4)]
    laje = el.Laje("L1", tipo="Treliçada", contorno=contorno, espessura=0.16,
                   nervura=el.NervuraLaje(forma, 0.04, 90.0, 0.0))
    laje.cargas.append(el.CargaAplicada(valor=carga, descricao="revestimento"))
    tipo.lajes.append(laje)
    return proj, ed, tipo, laje


def _pilares(ed, tipo):
    from estructo.lajes import processamento as lpr
    return [poli for _id, _n, poli in lpr._pilares_da_planta(ed, tipo)]


def test_lado_sobre_duas_vigas_em_seguida_e_apoio():
    from estructo.modelo import pavimento_tipo as pt
    _proj, ed, tipo, laje = _laje(com_pilar=False)
    p = pn.painel(ed, tipo, pt.ler(laje, tipo.id, 1), lambda v: 0.025)
    a = p.apoios["y1"]
    # a viga de nome é a que mais cobre (empate: a primeira por nome), a largura é a menor das duas (D-1392)
    assert not a.livre and a.viga in ("V3a", "V3b") and a.b == pytest.approx(0.20)


def test_lado_sobre_viga_pilar_viga_e_apoio():
    from estructo.modelo import pavimento_tipo as pt
    _proj, ed, tipo, laje = _laje(com_pilar=True)
    lida = pt.ler(laje, tipo.id, 1)
    # sem os pilares a folga de 40 cm entre V3a e V3b continua recusada (comportamento antigo, maciça)
    with pytest.raises(pn.ErroPainel, match="y1"):
        pn.painel(ed, tipo, lida, lambda v: 0.025)
    p = pn.painel(ed, tipo, lida, lambda v: 0.025, pilares=_pilares(ed, tipo))
    # V3a e V3b cobrem 2,8 m cada: empate, fica a primeira por nome
    assert p.apoios["y1"].viga == "V3a" and p.apoios["y1"].b == pytest.approx(0.20)


def test_lado_com_buraco_sem_pilar_continua_recusado():
    from estructo.modelo import pavimento_tipo as pt
    _proj, ed, tipo, laje = _laje(com_pilar=False, falta="V3b")
    with pytest.raises(pn.ErroPainel, match="y1"):
        pn.painel(ed, tipo, pt.ler(laje, tipo.id, 1), lambda v: 0.025, pilares=_pilares(ed, tipo))


def test_trelicada_com_lado_em_viga_pilar_viga_dimensionada():
    from estructo.analitico import combinacoes as cm
    from estructo.fundacoes.blocos import cargas as cb
    from estructo.lajes import processamento as lpr
    from estructo.vigas import processamento as vp
    q = 4.0
    proj, ed, tipo, laje = _laje(com_pilar=True, carga=q)
    proc = vp.resolver_grelha(proj, ed, tipo.id)
    proc.combinacoes = [cm.CombinacaoAnalise("PERM", cb.ELU, (("Permanente", 1.0),), "teste")]
    lp = lpr.processar_pavimento(proj, ed, tipo.id, proc=proc).lajes[laje.id]
    assert lp.ok, lp.erro
    t = lp.trelicada
    # oráculo: vão livre 4,00 − 0,10 − 0,10 = 3,80 m; apoio de 10 cm em cada viga de 20 cm (D-1393) → 10 + 380 + 10
    assert {(tp.lap_e, tp.liv, tp.lap_d) for tp in t.tipos} == {(10, 380, 10)}
    # vigota no meio de V3a (x ≈ 1,5): biapoiada entre V1 e V3a, M = q·i·l²/8 com l entre eixos = 4 m
    meio = min(t.vigotas, key=lambda v: abs(v.coord - 1.5))
    assert meio.md == pytest.approx(q * 0.42 * 4.0 ** 2 / 8, rel=0.10)


def test_pilar_na_mesma_reta_fora_do_lado_nao_atrapalha():
    # OBRA-3 02-SUPERIOR L107: lado x0 sobre V114 + V115, com outro pilar mais adiante na mesma linha de vigas; o pilar
    # fora do lado não pode fechar a conta como «trecho sem viga»
    from types import SimpleNamespace
    vigas = [SimpleNamespace(nome="V1", b=0.14, pontos=[(0.0, -2.0), (0.0, 2.0)]),
             SimpleNamespace(nome="V2", b=0.19, pontos=[(0.0, 2.0), (0.0, 6.0)])]
    pilar_longe = [(-0.1, 7.0), (0.1, 7.0), (0.1, 7.3), (-0.1, 7.3)]
    v, b = pn._varias_vigas(SimpleNamespace(vigas=vigas), (0.0, 0.0), (0.0, 5.0), [pilar_longe])
    # de 0 a 5: V1 cobre 2,0 m (0 a 2) e V2 3,0 m (2 a 5): a de nome é V2, a largura a menor (14 cm)
    assert (v.nome, b) == ("V2", 0.14)


def test_titulo_e_dimensao_da_trelicada_sempre_na_horizontal():
    # pedido do Eng. Rodrigo (10/12/2026): título e «h=» da laje sempre na horizontal, mesmo com as vigotas em y (pode
    # ficar sobre as vigotas)
    from estructo.analitico import combinacoes as cm
    from estructo.aplicacoes import trelicada_desenho as td
    from estructo.aplicacoes import laje_desenho as ld
    from estructo.fundacoes.blocos import cargas as cb
    from estructo.lajes import processamento as lpr
    from estructo.vigas import processamento as vp
    proj, ed, tipo, laje = _laje(com_pilar=True)
    proc = vp.resolver_grelha(proj, ed, tipo.id)
    proc.combinacoes = [cm.CombinacaoAnalise("PERM", cb.ELU, (("Permanente", 1.0),), "teste")]
    lp = lpr.processar_pavimento(proj, ed, tipo.id, proc=proc).lajes[laje.id]
    doc = td.documento_montagem(ed, tipo, [lp])
    textos = [o.anotacao for o in doc.objetos if o.anotacao is not None and o.nivel == ld.N_NOME
              and o.anotacao.texto in ("L1", "h=16")]
    assert {t.texto for t in textos} == {"L1", "h=16"}
    assert all(abs(t.angulo) < 1e-9 for t in textos)
    nome = next(t for t in textos if t.texto == "L1")
    h = next(t for t in textos if t.texto == "h=16")
    assert nome.pontos[0][1] > h.pontos[0][1]               # o nome em cima, o h= embaixo
    assert 0.0 < nome.pontos[0][0] < 6.0 and 0.0 < nome.pontos[0][1] < 4.0     # dentro da laje


def test_caixa_do_texto_em_pe_do_tqs():
    # texto de 10 mm de largura e 3,2 de altura girado 90° em (1, 1) na escala 1:50 (mm = 0,05 m/mm): ocupa x de
    # 1 − 0,16 a 1 e y de 1 a 1 + largura·0,05
    import math
    from estructo.aplicacoes import trelicada_desenho as td
    from estructo.desenho.fonte_romans import largura_do_texto
    x0, y0, x1, y1 = td._caixa_texto_girado((1.0, 1.0), "L202", 3.2, 0.05, math.pi / 2)
    w = largura_do_texto("L202", 3.2) * 0.05
    assert (x0, x1) == (pytest.approx(1.0 - 0.16), pytest.approx(1.0))
    assert (y0, y1) == (pytest.approx(1.0), pytest.approx(1.0 + w))


def test_justapostas_em_planta_iguais_como_o_tqs():
    # cartão do Eng. Rodrigo (10/12/2026): como a planta positiva do TQS (OBRA-2 025, VT105B: 3 × 11,7 cm encostadas no
    # vão de 35 cm). Coordenadas do cálculo: 32,206 + (i + 0,5)·0,35/3; cada uma desenhada com 0,35/3, encostadas
    from estructo.aplicacoes import trelicada_desenho as td
    b0 = 32.206
    cs = [b0 + (i + 0.5) * 0.35 / 3 for i in range(3)] + [31.761, 33.001]       # + duas correntes
    f = td._faixas_das_justapostas(cs, 0.49)
    assert set(f) == {round(c, 4) for c in cs[:3]}                              # as correntes ficam de fora
    desenhos = [f[round(c, 4)] for c in cs[:3]]
    assert all(w == pytest.approx(0.35 / 3, abs=2e-4) for _c, w in desenhos)
    assert desenhos[0][0] - desenhos[0][1] / 2 == pytest.approx(b0, abs=2e-4)
    assert desenhos[2][0] + desenhos[2][1] / 2 == pytest.approx(b0 + 0.35, abs=2e-4)


def test_tipos_das_justapostas_encostados_ficam_sobre_a_propria_vigota():
    # Eng. Rodrigo (10/12/2026): «mantenha o texto da vigota sobre ela, como no TQS»: VT105B ×3 da OBRA-2 com os textos
    # lado a lado. Dois tipos em pé de 2 mm a 2,34 mm de passo (1:50) se encostam sem se sobrepor: não andam.
    import math
    from estructo.aplicacoes import laje_desenho as ld
    from estructo.aplicacoes import trelicada_desenho as td
    mm = 50 / 1000.0
    objs = [ld._texto(td.N_TIPO_VIGOTA, "VT1B", (1.0 + i * 0.117, 2.0), td.TIPO_VIGOTA_MM, math.pi / 2)
            for i in range(3)]
    td._afastar_tipos_dos_rotulos(objs, mm)
    assert [o.anotacao.pontos[0] for o in objs] == [(1.0 + i * 0.117, 2.0) for i in range(3)]
    # sobrepostos (passo de 1,2 mm, OBRA-3 R02 VT103 a 6 cm) continuam saindo do lugar (outro lado ou ao longo)
    objs = [ld._texto(td.N_TIPO_VIGOTA, "VT1B", (1.0 + i * 0.06, 2.0), td.TIPO_VIGOTA_MM, math.pi / 2)
            for i in range(2)]
    td._afastar_tipos_dos_rotulos(objs, mm)
    assert objs[1].anotacao.pontos[0] != (1.06, 2.0)
