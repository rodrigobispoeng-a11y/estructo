"""W.1–W.4, fatia 1 (23/11/2026): viga protendida biapoiada do modelo → VigaCalc → passiva no dimensionamento e na
armação das vigas de concreto armado (`estructo/protensao/processamento.py`).

Oráculos à mão (sem o código):
- cortante de carga uniforme w num vão a–b: V(x) = V(a) − w·(x − a); de dois pontos, w = −ΔV/Δx; salto de V para baixo de
  P numa carga concentrada P (equilíbrio do elemento);
- biapoiada de vão ℓ com g uniforme: M_máx = g·ℓ²/8 (estática);
- flexão simples, retângulo, C35, CA-50, bloco retangular (NBR 6118:2023, 17.2.2): 0,85·fcd·0,8·x·bw = As·fyd e
  Md = As·fyd·(d − 0,4·x).
"""
from __future__ import annotations

import math

import pytest

from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.protensao import processamento as pp
from estructo.protensao.vigacalc import esforcos as ef
from estructo.vigas import processamento as pr

from test_grelha_pavimento import _pilar

pytestmark = pytest.mark.usefixtures("vigas_materiais_classe_antes_d2429")   # D-2429


def test_cargas_tiradas_da_cortante():
    """V de 30 kN caindo a 10 kN/m de 0 a 2 m, salto de 15 kN em x = 2 (carga concentrada de 15 kN), e depois a mesma
    queda até 4 m; os saltos nos apoios (x = 0 e 4) são reações e não viram carga."""
    x = (0.0, 0.0, 1.0, 2.0, 2.0, 3.0, 4.0, 4.0)
    v = (0.0, 30.0, 20.0, 10.0, -5.0, -15.0, -25.0, 0.0)
    distr, pont = pp.cargas_do_diagrama(x, v, 0.0, 4.0, ef.G)
    assert [(p.x, p.p) for p in pont] == [(2.0, pytest.approx(1.5))]        # tf (15 kN ÷ 10)
    assert all(d.w1 == pytest.approx(1.0) and d.w2 == pytest.approx(1.0) for d in distr)   # 10 kN/m = 1 tf/m
    assert sum(d.x2 - d.x1 for d in distr) == pytest.approx(4.0)


def _caso(L=10.0, g=25.0, q=10.0, apoios=2):
    ed = Edificio("P", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                  Pavimento("Térreo", 3.0, 3.0, "Tipo")])
    proj = Projeto(edificios=[ed])
    fund, ter = ed.pavimentos
    xs = [0.0, L] if apoios == 2 else [0.0, L / 2, L]
    for i, x in enumerate(xs, start=1):
        _pilar(ed, f"P{i}", x, 0.0, fund, fund, b=0.30, h=0.30)
    v = el.Viga("V1", b=0.25, h=0.70, pontos=[(0.0, 0.0), (L, 0.0)], protensao="Viga protendida",
                sem_peso_proprio=True)
    v.cargas.append(el.CargaAplicada(valor=g, descricao="laje"))
    v.cargas.append(el.CargaAplicada(natureza="Variável", valor=q, descricao="uso"))
    ter.vigas.append(v)
    return proj, ed, ter, v


def test_biapoiada_cargas_e_momento_da_grelha_no_vigacalc():
    """g = 25 kN/m e q = 10 kN/m em ℓ = 10 m entre os centros dos pilares: no modelo do VigaCalc, Mg = 25·10²/8 =
    312,5 kN·m e Mq = 125 kN·m no meio; fck dos protendidos (C35, D-530)."""
    proj, ed, ter, v = _caso()
    proc = pr.resolver_grelha(proj, ed, ter.id)
    pp.processar_protendidas(proj, ed, proc)
    vp = proc.vigas[v.id]
    assert vp.erro is None
    prot = vp.protensao
    assert prot.fck == 35.0 and prot.modelo.tramos[0].vao == pytest.approx(10.0)
    r = prot.dimensionamento
    assert r.cg.mg.max() == pytest.approx(312.5, rel=2e-3)
    assert r.cg.mq_max.max() == pytest.approx(125.0, rel=2e-3)
    assert r.n >= 1 and r.ok_servico


def test_passiva_no_dimensionamento_das_vigas_de_concreto_armado():
    """Na seção do vão, a área adotada é a passiva do VigaCalc naquela seção (ou a mínima da protendida, a maior) e
    a armação é a das vigas de concreto armado (mesmo `armar_viga`), com a área colocada cobrindo a pedida."""
    proj, ed, ter, v = _caso()
    proc = pr.resolver_grelha(proj, ed, ter.id)
    pp.processar_protendidas(proj, ed, proc)
    vp = proc.vigas[v.id]
    r = vp.protensao.dimensionamento
    (sf,) = [s for s in vp.dimensionamento.flexao if s.rotulo == "Vão 1"]
    pedida = max(pp.area_da_passiva(vp.protensao, sf.s, "inf"), float(r.as_min))
    assert sf.resultado.as_adotada == pytest.approx(pedida, rel=1e-3)
    assert sf.resultado.as_min == pytest.approx(float(r.as_min))
    inf = [b for b in vp.armacao.barras if b.face == "inferior"]
    area = sum(b.qtd * math.pi * (b.phi / 20.0) ** 2 for b in inf)
    assert area >= pedida - 1e-6


def test_momento_equivalente_contra_o_bloco_retangular():
    """bw = 0,25, h = 0,70, d′ = 0,05 (d = 0,65), C35, CA-50, As = 6 cm²: x = As·fyd/(0,85·fcd·0,8·bw) e
    Md = As·fyd·(d − 0,4x), à mão."""
    fcd, fyd = 35e3 / 1.4, 500e3 / 1.15                       # kPa
    As = 6e-4
    x = As * fyd / (0.85 * fcd * 0.8 * 0.25)
    md = As * fyd * (0.65 - 0.4 * x)                           # kN·m
    assert pp.momento_equivalente(6.0, 0.25, 0.70, 0.05, 35.0, 500.0) == pytest.approx(md, rel=1e-4)


def test_viga_continua_dois_tramos_fatia2():
    """Fatia 2 (23/11/2026): contínua de dois tramos de 8 m. O modelo do VigaCalc tem um tramo entre centros de apoios
    vizinhos e só as cargas (o salto da cortante sobre o apoio interno é reação, não carga): g = 25 kN/m em 16 m =
    400 kN = 40 tf. O hiperestático de protensão vem só das reações dos apoios, logo é linear em cada tramo e nulo nas
    extremidades (Lin & Burns, cap. 10): M_hip(4 m) = M_hip(8 m)/2."""
    import numpy as np
    proj, ed, ter, v = _caso(L=16.0, apoios=3)
    v.b = 0.35
    proc = pr.resolver_grelha(proj, ed, ter.id)
    pp.processar_protendidas(proj, ed, proc)
    vp = proc.vigas[v.id]
    assert vp.erro is None
    r = vp.protensao.dimensionamento
    m = r.cg.modelo
    assert [t.vao for t in m.tramos] == pytest.approx([8.0, 8.0]) and m.ext == ("apoio", "apoio")
    assert not m.pontuais
    g = sum((d.x2 - d.x1) * d.w1 for d in m.distribuidas if d.tipo == "g")
    assert g == pytest.approx(40.0, rel=1e-6)
    mh = lambda x: float(np.interp(x, r.x, r.m_hip))         # noqa: E731
    assert abs(mh(0.0)) < 1e-6 and abs(mh(16.0)) < 1e-6 and abs(mh(8.0)) > 1.0
    assert mh(4.0) == pytest.approx(mh(8.0) / 2, rel=1e-3) and mh(12.0) == pytest.approx(mh(8.0) / 2, rel=1e-3)
    from estructo.protensao import desenho as pdes
    info = pdes.documento(vp, v).aplicacao["protensao"]
    assert "erro" not in info and info["objetos_cabos"] and info["tabela"][0]["cordoalhas"] == r.n


def test_viga_com_balanco_fatia2():
    """Balanço de 2,5 m depois do P2: o último tramo vai do centro do P2 à ponta livre (extremidade livre)."""
    proj, ed, ter, v = _caso(L=10.0, g=15.0, q=5.0)
    v.b = 0.35
    v.pontos = [(0.0, 0.0), (12.5, 0.0)]
    proc = pr.resolver_grelha(proj, ed, ter.id)
    pp.processar_protendidas(proj, ed, proc)
    vp = proc.vigas[v.id]
    assert vp.erro is None
    m = vp.protensao.dimensionamento.cg.modelo
    assert [t.vao for t in m.tramos] == pytest.approx([10.0, 2.5]) and m.ext == ("apoio", "livre")


def test_viga_nao_protendida_fica_com_o_concreto_armado():
    proj, ed, ter, v = _caso()
    v.protensao = "Não"
    proc = pr.resolver_grelha(proj, ed, ter.id)
    pp.processar_protendidas(proj, ed, proc)
    assert v.id not in proc.vigas


def test_texto_alinhado_passa_ao_canto_pela_largura_romans():
    """Um TEXT centrado em (100, 50) com largura w na Romans passa a ser inserido em (100 − w/2, 50): o canto esquerdo
    de baixo de uma caixa de largura w centrada em 100 (geometria)."""
    import ezdxf
    from estructo.desenho.fonte_romans import largura_do_texto
    from estructo.protensao import desenho as pdes
    d = ezdxf.new()
    t = d.modelspace().add_text("33.4", dxfattribs={"height": 2.0})
    t.set_placement((100.0, 50.0), align=ezdxf.enums.TextEntityAlignment.BOTTOM_CENTER)
    pdes.textos_pelo_canto(d)
    w = largura_do_texto("33.4", 2.0)
    assert (t.dxf.insert.x, t.dxf.insert.y) == (pytest.approx(100.0 - w / 2), pytest.approx(50.0))
    assert t.dxf.halign == 0


def test_documento_da_protendida_tem_a_passiva_e_os_cabos_abaixo():
    """O documento é o «armadura_viga» das vigas de concreto armado com os cabos do VigaCalc abaixo da passiva,
    em níveis próprios (camadas PROT-*), e alinhados em x pelo início da viga."""
    from estructo.aplicacoes import viga_desenho as vd
    from estructo.protensao import desenho as pdes
    proj, ed, ter, v = _caso()
    v.b = 0.35                                      # 10 placas cabem na face 35 x 70 (em 25 não cabem: limite do app)
    proc = pr.resolver_grelha(proj, ed, ter.id)
    pp.processar_protendidas(proj, ed, proc)
    vp = proc.vigas[v.id]
    passiva = vd.documento(vp.dimensionamento, vp.armacao, "V1")
    doc = pdes.documento(vp, v)
    info = doc.aplicacao["protensao"]
    assert "erro" not in info and info["cordoalhas"] == vp.protensao.dimensionamento.n
    ids = set(info["objetos_cabos"])
    cabos = [o for o in doc.objetos if o.id in ids]
    fret = set(info["fretagem"]["objetos"])            # a fretagem atrás das placas (D-536, 27/11/2026)
    assert len(doc.objetos) == len(passiva.objetos) + len(cabos) + len(fret) and cabos and fret
    # o título «ELEVAÇÃO DOS CABOS» vai no nível «Título» da viga (Eng. Rodrigo, 06/12/2026)
    assert {o.nivel for o in cabos} <= ({n for n, _ in pdes.NIVEIS_CABOS.values()}
                                       | {pdes.NIVEL_OUTROS[0], pdes.NIVEL_LINHAS_EIXOS[0], vd.N_TITULO})
    y_passiva, _ = pdes._limites_y(passiva.objetos)
    _, y_cabos = pdes._limites_y(cabos)
    assert y_cabos == pytest.approx(y_passiva - pdes.FOLGA_ABAIXO)
    assert info["origem_cabos"][0] == pytest.approx(vp.entrada.s_inicio)


def test_placas_que_nao_cabem_saem_so_com_a_passiva_e_o_motivo():
    """8 placas em pé a 15 cm entre eixos e folga de 2 cm não cabem em 15 cm de largura (o VigaCalc recusa)."""
    from estructo.protensao import desenho as pdes
    proj, ed, ter, v = _caso()
    v.b = 0.15
    proc = pr.resolver_grelha(proj, ed, ter.id)
    pp.processar_protendidas(proj, ed, proc)
    doc = pdes.documento(proc.vigas[v.id], v)
    assert "não cabem" in doc.aplicacao["protensao"]["erro"]


def test_detalhamento_do_modelo_sai_com_os_cabos():
    """O detalhamento das vigas do modelo (o mesmo do processamento global e da emissão) usa o documento da
    protendida para a viga marcada."""
    from estructo.aplicacoes import vigas_do_modelo as vm
    proj, ed, ter, v = _caso()
    v.b = 0.35
    docs, _avisos = vm.documentos(proj, ed)
    (doc,) = [d for d in docs if d.pavimento_id == ter.id]
    assert doc.aplicacao["protensao"]["objetos_cabos"]


def test_titulo_da_elevacao_dos_cabos():
    """Pedido do Eng. Rodrigo (23/11/2026): a elevação dos cabos sai com o título «ELEVAÇÃO DOS CABOS»."""
    from estructo.protensao import desenho as pdes
    proj, ed, ter, v = _caso()
    v.b = 0.35
    proc = pr.resolver_grelha(proj, ed, ter.id)
    pp.processar_protendidas(proj, ed, proc)
    doc = pdes.documento(proc.vigas[v.id], v)
    ids = set(doc.aplicacao["protensao"]["objetos_cabos"])
    textos = [getattr(o.anotacao, "texto", "") for o in doc.objetos if o.id in ids and o.anotacao is not None]
    assert "ELEVAÇÃO DOS CABOS" in textos and "V1" not in textos
    # embaixo do título, a escala horizontal e, na outra linha, a vertical (23/11/2026)
    pos = {getattr(o.anotacao, "texto", ""): o.anotacao.pontos[0] for o in doc.objetos
           if o.id in ids and o.anotacao is not None}
    assert "ESC. 1:50" not in pos
    assert pos["ELEVAÇÃO DOS CABOS"][1] > pos["ESC H=1:50"][1] > pos["ESC V=1:50"][1]
    assert pos["ESC H=1:50"][0] == pytest.approx(pos["ESC V=1:50"][0])


def test_linhas_dos_eixos_em_traco_longo_traco_curto():
    """Pedido do Eng. Rodrigo (23/11/2026): as linhas dos eixos da elevação dos cabos em traço longo-traço curto, o das
    faces dos apoios das vigas (o tipo de linha sai pelo nome do nível, `saida_folha.tipo_de_linha_do_nivel`); os
    balões continuam contínuos."""
    from estructo.desenho import saida_folha as sf
    from estructo.protensao import desenho as pdes
    proj, ed, ter, v = _caso()
    v.b = 0.35
    proc = pr.resolver_grelha(proj, ed, ter.id)
    pp.processar_protendidas(proj, ed, proc)
    doc = pdes.documento(proc.vigas[v.id], v)
    numero, nome = pdes.NIVEL_LINHAS_EIXOS
    assert sf.tipo_de_linha_do_nivel(nome) == sf.LINHA_TQS_EIXO
    linhas = [o for o in doc.objetos if o.nivel == numero]
    assert len(linhas) >= 12 and all(o.primitiva is not None and o.primitiva.tipo in ("Linha", "Polilinha")
                                     for o in linhas)
    assert all(o.primitiva.tipo != "Círculo" for o in doc.objetos if o.nivel == numero)
    assert any(o.primitiva is not None and o.primitiva.tipo == "Círculo" for o in doc.objetos
               if o.nivel == pdes.NIVEIS_CABOS["PROT-EIXOS"][0])


def test_tick_na_face_inferior_em_cada_eixo():
    """Pedido do Eng. Rodrigo (23/11/2026): o tick a 45° das cotas também na face inferior da viga, em cada eixo
    (um traço de (x − t, −t) a (x + t, t), t = 3 cm a 1:50, como o do encontro com o cabo)."""
    from estructo.protensao import cabos
    proj, ed, ter, v = _caso()
    v.b = 0.35
    proc = pr.resolver_grelha(proj, ed, ter.id)
    pp.processar_protendidas(proj, ed, proc)
    vp = proc.vigas[v.id]
    dxf, det, a = cabos.documento_dxf(vp.protensao, vp.entrada, "V1", v)
    linhas = [(e.dxf.start, e.dxf.end) for e in dxf.modelspace().query('LINE[layer=="PROT-COTAS"]')]
    for x, _o in cabos.pdet.eixos_finais(det, cabos.ped.para_ajustes(a)):
        assert any(abs(p0.x - (x - 3)) < 1e-6 and abs(p0.y + 3) < 1e-6 and abs(p1.x - (x + 3)) < 1e-6
                   and abs(p1.y - 3) < 1e-6 for p0, p1 in linhas), x


def test_afastar_textos_da_linha_da_cota_e_do_eixo():
    """Pedido de 23/11/2026: texto da cota e da ordenada afastado da linha (folga de 1 mm de papel na escala)."""
    import ezdxf
    from estructo.protensao import desenho as pdes
    d = ezdxf.new()
    m = d.modelspace()
    m.add_line((0, 0), (100, 0), dxfattribs={"layer": "PROT-COTAS"})
    m.add_text("100", dxfattribs={"layer": "PROT-COTAS", "height": 10.0, "insert": (40, 1.0)})
    m.add_line((200, 0), (200, 100), dxfattribs={"layer": "PROT-EIXOS"})
    m.add_text("33.4", dxfattribs={"layer": "PROT-COTAS", "height": 10.0, "insert": (199.0, 20), "rotation": 90})
    pdes.afastar_textos(d, 50)
    folga = pdes.FOLGA_TEXTO_MM * 50 / 10.0      # 5 cm reais na escala 1:50
    t_h, t_v = list(m.query("TEXT"))
    assert t_h.dxf.insert.y == pytest.approx(folga)
    assert 200.0 - t_v.dxf.insert.x == pytest.approx(folga)


def test_passiva_segue_os_criterios_de_bitola_das_vigas(monkeypatch):
    """OBRA-3 R02, VP201 (Eng. Rodrigo, 09/12/2026): a passiva da protendida usa os mesmos critérios de detalhamento
    das vigas de concreto armado (bitola de flexão por seção, barras por face, folga), não os padrões da armação
    (Ø16 fixo, sem limite de barras, que davam 4 camadas de 2 Ø16 no apoio)."""
    from estructo.vigas import armacao as am
    proj, ed, ter, v = _caso()
    proc = pr.resolver_grelha(proj, ed, ter.id)
    usados = []
    original = am.armar_viga
    monkeypatch.setattr(am, "armar_viga", lambda dim, par: usados.append(par) or original(dim, par))
    pp.processar_protendidas(proj, ed, proc)
    assert proc.vigas[v.id].erro is None
    # D-2003: a passiva da protendida fica sem os grampos do trecho reto (o cabo ancora o tirante do apoio extremo)
    from dataclasses import replace
    assert usados == [replace(pr.parametros_armacao(proj, ed, v), ancoragem_reta_no_apoio=False)]
    assert usados[0].bitolas_flexao == (8.0, 10.0, 12.5, 16.0, 20.0, 25.0) and usados[0].max_barras_flexao == 4


def test_corte_das_ancoragens_na_escala_do_corte_da_secao():
    """Eng. Rodrigo (09/12/2026): o corte das ancoragens ativa/passiva na mesma escala do corte da seção de concreto
    armado (1:25), com a elevação em 1:50."""
    from estructo.aplicacoes import viga_desenho as vd
    from estructo.protensao.vigacalc import protensao_dxf as pdxf
    assert (vd.E, vd.S) == (50, 25) and vd.E / pdxf.CORTE == vd.S


def test_negativos_da_mesma_zona_nao_se_empilham():
    """OBRA-3 R02, VP201 (Eng. Rodrigo, 09/12/2026): apoios na mesma zona de Md < 0 davam uma longa idêntica por
    apoio (4 camadas de 2 Ø10 iguais); a longa que já cobre a zona com área suficiente serve aos outros apoios."""
    proj, ed, ter, v = _caso(L=8.0, g=1.0, q=0.5, apoios=3)      # sem o ajuste: 3 longas 2 Ø12,5 iguais
    proc = pr.resolver_grelha(proj, ed, ter.id)
    pp.processar_protendidas(proj, ed, proc)
    vp = proc.vigas[v.id]
    assert vp.erro is None
    sup = [(b.phi, round(b.s0, 3), round(b.s1, 3)) for b in vp.armacao.barras
           if b.face == "superior" and b.papel == "principal"]
    assert len(sup) == len(set(sup))
