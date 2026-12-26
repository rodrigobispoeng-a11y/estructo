"""VP.8 (06/12/2026): na calculadora protendida, a passiva e os cabos num detalhe só, no editor de armaduras com a aba
«Protensão» (pedido do Eng. Rodrigo: «quero ver a armadura passiva junto com a elevação dos cabos; quero ver os botões
de edição das elevações, de ajuste de traçado, como no FNSvigas»).

Oráculos por construção (sem número de livro): o x da face externa do 1º apoio é o mesmo na passiva e nos cabos; a
«Elevação do cabo» leva o grip pedido ao z pedido quando o raio mínimo permite (e não passa do cobrimento); o
«Trecho reto do cabo» deixa todos os grips do trecho na mesma altura; os ajustes do detalhe não mudam o cálculo."""
from __future__ import annotations

import pytest

from estructo.protensao import editor as pe
from estructo.protensao import vpro


def _viga():
    return vpro.viga_avulsa("V1", 1000.0, 30.0, 30.0, 30.0, 50.0, 25.0, 140.0, 60.0)


def test_documento_tem_passiva_e_cabos_com_a_aba_protensao():
    v = _viga()
    res = vpro.calcular(v)
    doc = vpro.documento_viga(res)
    info = pe.info_do_documento(doc)
    assert info is not None and "erro" not in info
    assert info["cabo"] == "C1" and info["cordoalhas"] == v.cabos[0].n
    ids = set(info["objetos_cabos"])
    passiva = [o for o in doc.objetos if o.id not in ids]
    cabos = [o for o in doc.objetos if o.id in ids]
    assert any(o.ferro is not None for o in passiva) and cabos
    # a elevação dos cabos fica abaixo da passiva, com a face externa do 1º apoio no mesmo x (s_inicio da viga)
    assert info["origem_cabos"][0] == pytest.approx(v.s_inicio)
    y_cabos = max(y for o in cabos for y in _ys(o))
    y_passiva = min(y for o in passiva for y in _ys(o))
    assert y_cabos < y_passiva
    # a ponta do cabo (x do cálculo) é o eixo do 1º apoio
    assert info["ponta"] == pytest.approx(v.eixos[0])


def _ys(o):
    for campo in ("linha", "polilinha", "texto", "anotacao", "ferro", "circulo", "arco", "hachura", "cota"):
        g = getattr(o, campo, None)
        if g is None:
            continue
        pts = getattr(g, "pontos", None) or ([g.posicao] if hasattr(g, "posicao") else None) \
            or ([g.centro] if hasattr(g, "centro") else None) or ([g.p1, g.p2] if hasattr(g, "p1") else None)
        if pts:
            return [p[1] for p in pts]
    return []


def test_elevacao_do_cabo_move_o_grip_e_recalcula():
    v = _viga()
    res = vpro.calcular(v)
    info = pe.info_do_documento(vpro.documento_viga(res))
    g = vpro.grips(v)[3]                       # 4/12 do vão
    alvo = v.cabos[0].z(g) + 3.0               # pouco: o raio mínimo permite
    x = info["ponta"] + (g - v.eixos[0])
    acao = pe.acao("Elevação do cabo", [pe.para_m(info, x, 0), pe.para_m(info, x, alvo)], info)
    assert acao["tipo"] == "cabo"
    cabos, aj = vpro.aplicar_acao(v, {}, "C1", acao)
    assert cabos[0].z(g) == pytest.approx(alvo, abs=0.2) and aj == {}
    assert vpro.raio_minimo(cabos[0]) >= vpro.R_MIN_PADRAO - 1e-6
    # nunca além da viga: pedido abaixo do cobrimento para no cobrimento
    acao = pe.acao("Elevação do cabo", [pe.para_m(info, x, 0), pe.para_m(info, x, 1.0)], info)
    cabos, _ = vpro.aplicar_acao(v, {}, "C1", acao, r_min=1.0)
    assert min(p.z for p in cabos[0].elevacao) >= vpro.Z_MIN - 1e-9


def test_trecho_reto_deixa_os_grips_na_mesma_altura():
    v = _viga()
    res = vpro.calcular(v)
    info = pe.info_do_documento(vpro.documento_viga(res))
    g = vpro.grips(v)
    xa, xb = info["ponta"] + g[4] - v.eixos[0], info["ponta"] + g[6] - v.eixos[0]
    acao = pe.acao("Trecho reto do cabo", [pe.para_m(info, xa, 10), pe.para_m(info, xb, 10),
                                           pe.para_m(info, xb, 8.0)], info)
    cabos, _ = vpro.aplicar_acao(v, {}, "C1", acao)
    zs = [cabos[0].z(x) for x in (g[4], g[5], g[6])]
    assert max(zs) - min(zs) < 1e-6


def test_ajustes_do_detalhe_nao_mudam_o_calculo():
    v = _viga()
    res = vpro.calcular(v)
    cabos, aj = vpro.aplicar_acao(v, {}, "C1", {"tipo": "secoes_eixos"})
    assert [c.elevacao for c in cabos] == [c.elevacao for c in v.cabos]
    assert aj["C1"]["secoes"]
    doc = vpro.documento_viga(res, ajustes=aj)
    assert pe.info_do_documento(doc)["ajustes"]["secoes"] == aj["C1"]["secoes"]
    _c, aj2 = vpro.aplicar_acao(v, aj, "C1", {"tipo": "restaurar_detalhe"})
    assert "C1" not in aj2


def test_editor_da_calculadora_aplica_a_aba_protensao(qtbot):
    from estructo_ui.janelas import calculadora_vpro as cv
    jan = cv.JanelaCalculadoraVPro(_viga())
    qtbot.addWidget(jan)
    ed = jan.detalhar_passiva()
    assert ed is not None and jan.detalhar_cabos is not None
    assert "Protensão" in ed.ribbon.nomes_das_abas()
    assert ed.ribbon.nomes_das_abas()[ed.ribbon.currentIndex()] == "Protensão"
    info = pe.info_do_documento(ed.vista.doc)
    g = vpro.grips(jan.viga)[3]
    alvo = jan.viga.cabos[0].z(g) + 3.0
    x = info["ponta"] + g - jan.viga.eixos[0]
    assert ed.protensao_em("Elevação do cabo", [pe.para_m(info, x, 0), pe.para_m(info, x, alvo)])
    ed.aplicar_no_modelo()
    assert jan.viga.cabos[0].z(g) == pytest.approx(alvo, abs=0.2)       # a calculadora recalculou com o cabo novo
    assert jan.res is not None
    # Ctrl+Z volta o traçado
    assert ed.desfazer_acao()
    assert jan.viga.cabos[0].z(g) == pytest.approx(alvo - 3.0, abs=0.2)
    # «Gerar seções nos eixos» muda só o detalhe
    ed.pedir_protensao({"tipo": "secoes_eixos"})
    ed.aplicar_no_modelo()
    assert jan.ajustes_cabos["C1"]["secoes"]
    ed.close()


def test_apoios_da_avulsa_sao_pilares_na_elevacao():
    """Eng. Rodrigo (06/12/2026): «na elevação da armadura passiva, os pilares não foram adequadamente
    representados». O tipo do apoio da viga avulsa é o `PILAR` das vigas («pilar»), então a elevação desenha o pilar
    descendo 40 cm com a quebra e o nome abaixo, como nas vigas do modelo."""
    from estructo.vigas import entrada as en
    ent = vpro.entrada_avulsa(_viga())
    assert [a.tipo for a in ent.apoios] == [en.PILAR, en.PILAR]


def test_passiva_se_edita_como_a_viga_comum(qtbot):
    """Eng. Rodrigo (06/12/2026): «o editor de armaduras passivas deve permitir editar as armaduras passivas da mesma
    forma que o de uma viga convencional sem protensão». Os pedidos do editor comum das vigas (tipo de estribo,
    apagar barra, corte) vão à calculadora, que refaz a passiva com eles; Ctrl+Z volta."""
    from estructo_ui.janelas import calculadora_vpro as cv
    jan = cv.JanelaCalculadoraVPro(_viga())
    qtbot.addWidget(jan)
    ed = jan.detalhar_passiva()
    assert ed._viga_do_detalhe()[1] is not None            # as ferramentas das vigas enxergam a viga
    # tipo de estribo
    ed.tipo_estribo_pedido = "Fechado"
    assert ed.aplicar_no_modelo()
    assert jan.edicoes_passiva["tipo_estribo"] == "Fechado"
    assert ed.desfazer_acao() and jan.edicoes_passiva["tipo_estribo"] == "Automático"
    # apagar uma barra longitudinal pelo Delete do editor das vigas
    barras = [o for o in ed.vista.doc.objetos if o.ferro is not None and ed._barra_longitudinal(o) is not None]
    assert barras
    n_antes = len({o.ferro.marca for o in ed.vista.doc.objetos if o.ferro is not None})
    assert ed.apagar_na_viga([barras[0].id])
    assert ed.aplicar_no_modelo()
    assert jan.edicoes_passiva["edicoes_armadura"]
    assert len({o.ferro.marca for o in ed.vista.doc.objetos if o.ferro is not None}) <= n_antes
    # corte extra
    ed.corte_pedido = {"s": 2.0, "nome": "B"}
    assert ed.aplicar_no_modelo()
    assert jan.edicoes_passiva["cortes_extras"] == [{"s": 2.0, "nome": "B"}]
    ed.close()


def test_fretagem_calculada_e_detalhada():
    """«Calcular e detalhar» a fretagem (Eng. Rodrigo, 06/12/2026): o U atrás das placas pelo cálculo da viga do
    modelo (`protensao.fretagem`, Leonhardt: Tbd = 0,25·Pd·(1 − a/a1), D-536). Pd = 1,2·σpi·Ap por placa de uma
    cordoalha: σpi = min(0,80·1900; 0,88·1710) = 1504,8 MPa e Ap = 0,987 cm² (CP190 RB 12,7, NBR 7483:2021, tabela 2,
    a área do cálculo da fretagem) → 1,2·150,48·0,987 = 178,2 kN."""
    v = _viga()
    res = vpro.calcular(v)
    info = pe.info_do_documento(vpro.documento_viga(res, fretagem=True))
    fr = info["fretagem"]
    assert fr["placas"][0]["pd"] == pytest.approx(1.2 * 150.48 * 0.987, abs=0.1)
    marcas = fr["marcas"]
    assert marcas and fr["objetos"]
    sem = pe.info_do_documento(vpro.documento_viga(res, fretagem=False))
    assert "fretagem" not in sem


def test_3d_da_calculadora_passiva_cabos_e_fretagem_sem_choque_da_fretagem():
    """Revisão do 3D (Eng. Rodrigo, 06/12/2026: «verifique a vista 3D da protensão com a armadura passiva»): a
    colocação do detalhe da calculadora tem a passiva, as cordoalhas, as ancoragens realistas do VigaCalc e a fretagem
    no mesmo sistema (X da face externa do 1º apoio, dentro do prisma da viga); a perna do U da fretagem apoiada na
    longitudinal (por dentro, encostada) é contato esperado, sem C1 pelo envolvente."""
    from estructo.colisao import colocacao as co
    from estructo.colisao import ocorrencias as oc
    v = _viga()
    doc = vpro.documento_viga(vpro.calcular(v), fretagem=True)
    c = co.do_documento(doc)
    ids = [b.id for b in c.barras]
    assert any(i.startswith("cordoalha") for i in ids) and any(i.startswith("fretagemU") for i in ids)
    assert any(":superior:" in i for i in ids) and c.pecas                 # passiva e ancoragens
    L = v.comprimento / 100.0
    for b in c.barras:
        for x, y, z in b.pontos:
            assert -1e-6 <= x <= L + 1e-6 and -1e-6 <= y <= v.secao.bw / 100 and -1e-6 <= z <= v.secao.h / 100
    graves = [o for o in oc.verificar(c.barras, c.hospedeiros, c.contatos) if o.severidade == "grave"]
    assert not [o for o in graves if any(i.startswith("fretagem") or i.startswith("cordoalha") for i in o.ids)]


def test_titulo_da_elevacao_dos_cabos_como_o_da_viga():
    """Eng. Rodrigo (06/12/2026): o título «ELEVAÇÃO DOS CABOS» com a altura do título da viga: o mesmo nível «Título»
    (pena e cor) e a mesma altura de texto (4 mm, `desenho.titulos.TITULO_DETALHE_MM`)."""
    from estructo.aplicacoes import viga_desenho as vd
    from estructo.desenho.titulos import TITULO_DETALHE_MM
    doc = vpro.documento_viga(vpro.calcular(_viga()))
    titulos = {o.anotacao.texto: o for o in doc.objetos if o.anotacao is not None and o.nivel == vd.N_TITULO}
    assert "V1" in titulos and "ELEVAÇÃO DOS CABOS" in titulos
    assert titulos["ELEVAÇÃO DOS CABOS"].anotacao.altura_texto == titulos["V1"].anotacao.altura_texto == TITULO_DETALHE_MM


def test_detalhe_da_fretagem_ao_lado_da_secao_na_escala_do_corte():
    """Eng. Rodrigo (06/12/2026): o detalhe da fretagem ao lado do desenho da seção da passiva, na escala do corte
    (1:25 das vigas, `viga_desenho.S`): começa à direita da seção, com o topo no topo dela, e a altura da viga nele é
    h/25 de papel (50 cm → 2 cm de papel = 1 m do documento a 1:50)."""
    from estructo.aplicacoes import viga_desenho as vd
    from estructo.desenho import documento as dd
    from estructo.protensao import desenho as pdes
    v = _viga()
    doc = vpro.documento_viga(vpro.calcular(v), fretagem=True)
    info = pe.info_do_documento(doc)
    fret = set(info["fretagem"]["objetos"])
    cabos = set(info["objetos_cabos"])
    x_fim = v.s_inicio + v.comprimento / 100.0
    secao = [c for c in (dd.caixa_objeto(o) for o in doc.objetos if o.id not in fret | cabos)
             if c is not None and c[0] > x_fim]
    # (os U e as transversais na elevação dos cabos também são da fretagem: o detalhe é o que fica à direita da viga)
    det = [c for c in (dd.caixa_objeto(o) for o in doc.objetos if o.id in fret) if c is not None and c[0] > x_fim]
    assert secao and det
    assert min(c[0] for c in det) >= max(c[2] for c in secao)                       # ao lado, à direita
    tit = next(o for o in doc.objetos if o.id in fret and o.anotacao is not None
               and o.anotacao.texto == pdes.TITULO_FRETAGEM)
    # representação idêntica à da seção (Eng. Rodrigo, 06/12/2026): título «Det. Fretagem» como o «Corte A» (mesmo
    # nível e altura, na mesma linha), hachura do concreto, chamadas nos textos de armação; sem «ESC»
    corte_a = next(o for o in doc.objetos if o.anotacao is not None and o.anotacao.texto == "Corte A")
    assert pdes.TITULO_FRETAGEM == "Det. Fretagem"
    assert tit.nivel == corte_a.nivel == vd.N_TEXTOS
    assert tit.anotacao.altura_texto == corte_a.anotacao.altura_texto
    assert tit.anotacao.pontos[0][1] == pytest.approx(corte_a.anotacao.pontos[0][1], abs=1e-6)
    assert not any(o.anotacao is not None and str(o.anotacao.texto).startswith("ESC") for o in doc.objetos
                   if o.id in fret)
    hach = [dd.caixa_objeto(o) for o in doc.objetos if o.id in fret and o.nivel == vd.N_HACHURA_SECAO]
    assert hach and hach[0][3] - hach[0][1] == pytest.approx(v.secao.h / vd.S * vd.E / 100.0)   # h na escala do corte


def test_det_fretagem_u_magenta_croqui_chamadas_e_cotas():
    """Pedidos do Eng. Rodrigo (06/12/2026) no «Det. Fretagem», como no «Corte A»: o U dentro da seção em magenta (nível
    do estribo na seção, só contorno) e o croqui do U («C») embaixo como o ferro da tabela; a chamada pontilhada das
    transversais cortadas («2 ø 10» em cada perna, 4 por U); cotas no estilo da seção dos pilares (linha contínua no
    nível dos textos, verde); o bloco da ancoragem igual ao da elevação (nível das ancoragens)."""
    from estructo.aplicacoes import viga_desenho as vd
    from estructo.desenho import documento as dd
    from estructo.protensao import desenho as pdes
    v = _viga()
    doc = vpro.documento_viga(vpro.calcular(v), fretagem=True)
    info = pe.info_do_documento(doc)
    mu, mt = info["fretagem"]["marcas"][:2]
    x_fim = v.s_inicio + v.comprimento / 100.0
    det = [o for o in doc.objetos if o.id in set(info["fretagem"]["objetos"])
           and (dd.caixa_objeto(o) or (0,))[0] > x_fim]
    u_secao = [o for o in det if o.conjunto == f"N{mu}" and o.nivel == vd.N_NA_SECAO]
    assert len(u_secao) == 1 and u_secao[0].ferro is None
    croqui = [o for o in det if o.ferro is not None and o.ferro.marca == mu]
    assert len(croqui) == 1 and croqui[0].nivel == vd.N_FERRO and croqui[0].ferro.esquematico
    assert len(croqui[0].ferro.pontos) == 4                                       # o «C»
    assert dd.caixa_objeto(croqui[0])[3] < dd.caixa_objeto(u_secao[0])[1]          # embaixo do detalhe
    textos = [" ".join(str(o.anotacao.texto).split()) for o in det if o.anotacao is not None and o.conjunto == f"N{mt}"]
    assert textos.count("2") == 2 and textos.count("ø 10") >= 2                    # «2 ø 10» em cima e embaixo
    pont = [o for o in det if o.conjunto == f"N{mt}" and o.nivel == vd.N_COTA_PONTA]
    assert len(pont) == 2
    assert not any(o.nivel == vd.N_COTA_PONTA and not o.conjunto for o in det)      # cotas contínuas
    cotas = [o for o in det if o.nivel == pdes.N_COTAS_DETALHE]
    assert {str(o.anotacao.texto) for o in cotas if o.anotacao is not None} >= {"15", "5", "25", "40"}
    assert doc.nivel(pdes.N_COTAS_DETALHE).nome == "Cotas do detalhe"
    from estructo.desenho import cores_tela as ct
    assert ct.aci_na_tela("viga", "Cotas do detalhe", "texto", "15") == ct.VERDE
    assert ct.aci_na_tela("viga", "Cotas do detalhe", "linha") == ct.VERDE
    assert any(o.nivel == 245 for o in det)                                         # o bloco da ancoragem
