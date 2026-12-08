"""Tarja «IMPOSSÍVEL DIMENSIONAR» (pedido do Eng. Rodrigo, 07/12/2026): o elemento recusado pelo dimensionamento sai
com a geometria só, sem armadura, e a faixa vermelha da tarja «IGUALADO» a 45° por cima (D-1290).

Oráculos à mão: as cotas são as medidas do modelo (cm); a faixa a 45° tem os lados longos na direção (1, 1)/√2."""
import math
from types import SimpleNamespace

import pytest

from estructo.aplicacoes import detalhar as dtl
from estructo.aplicacoes import impossivel_dimensionar as imp
from estructo.desenho import tarja_igualado as tj


@pytest.fixture(scope="module")
def exemplo():
    from tools.exemplo_3d import projeto_exemplo
    p = projeto_exemplo()
    return p, p.edificios[0]


def _textos(doc):
    return [o.anotacao.texto for o in doc.objetos if o.anotacao is not None]


def _faixa(doc):
    return next(o.primitiva for o in doc.objetos if o.nivel == tj.N_TARJA_IMPOSSIVEL and o.primitiva is not None)


def _so_geometria(doc):
    """Sem ferro nem tabela, com a tarja a 45° no nível próprio (vermelho na tela) e o texto da tarja."""
    from estructo.desenho.cores_tela import VERMELHO, aci_na_tela
    assert not any(o.ferro is not None or o.tabela is not None for o in doc.objetos)
    assert tj.impossivel(doc) and doc.nivel(tj.N_TARJA_IMPOSSIVEL).nome == "Tarja IMPOSSÍVEL DIMENSIONAR"
    assert aci_na_tela("impossivel_dimensionar", tj.NOME_NIVEL_IMPOSSIVEL, "linha") == VERMELHO
    texto = next(o.anotacao for o in doc.objetos if o.nivel == tj.N_TARJA_IMPOSSIVEL and o.anotacao is not None)
    assert texto.texto == "IMPOSSÍVEL DIMENSIONAR" and texto.angulo == pytest.approx(math.pi / 4)
    a, b = _faixa(doc).pontos[:2]
    assert math.atan2(b[1] - a[1], b[0] - a[0]) == pytest.approx(math.pi / 4)
    assert doc.aplicacao["tipo"] == "impossivel_dimensionar"


def test_tarja_a_45_graus_centrada_na_caixa():
    """Caixa 2 × 1 m em 1:50: centro (1; 0,5); a faixa a 45° de comprimento √2·1 = 1,414 m (o lado menor a 45°) ou o
    mínimo da letra de 5 mm: 22 letras × 0,8 × 5 mm × 0,05 m/mm / 0,62 = 7,10 m, limitado pela diagonal √5 = 2,236 m."""
    from estructo.desenho import documento as dd
    doc = dd.DocumentoDesenho(tipo="armadura_viga", nome="X", escala=50)
    assert tj.tarjar_impossivel(doc, (0.0, 0.0, 2.0, 1.0))
    pts = _faixa(doc).pontos
    cx, cy = sum(p[0] for p in pts) / 4, sum(p[1] for p in pts) / 4
    assert (cx, cy) == pytest.approx((1.0, 0.5))
    comprimento = math.dist(pts[0], pts[1])
    assert comprimento == pytest.approx(math.sqrt(5.0) * (1 + 2 * tj.EXCESSO))
    # a mesma caixa com o limite maior: a faixa chega ao mínimo da letra (7,10 m)
    doc2 = dd.DocumentoDesenho(tipo="armadura_viga", nome="X", escala=50)
    tj.tarjar_impossivel(doc2, (0.0, 0.0, 2.0, 1.0), limite=(-10.0, -10.0, 10.0, 10.0))
    minimo = 22 * tj.LARGURA_LETRA * tj.TEXTO_MINIMO_MM * 0.05 / tj.OCUPACAO
    assert math.dist(*_faixa(doc2).pontos[:2]) == pytest.approx(minimo * (1 + 2 * tj.EXCESSO))
    # duas faixas no mesmo documento (duas lajes recusadas na planta): um nível só
    assert tj.tarjar_impossivel(doc, (5.0, 5.0, 7.0, 6.0))
    assert sum(1 for n in doc.niveis if n.numero == tj.N_TARJA_IMPOSSIVEL) == 1


def test_viga_elevacao_com_apoios_e_secao(exemplo):
    """V1 do Térreo do exemplo: 20 × 60, eixo de 14,00 m sobre P1, P2, P3 e P4."""
    _p, e = exemplo
    ter = next(x for x in e.pavimentos if x.nome == "Térreo")
    v1 = next(v for v in ter.vigas if v.nome == "V1")
    doc = imp.de_viga(v1, "VIG-03: bielas", ter.id, edificio=e)
    _so_geometria(doc)
    assert (doc.tipo, doc.nome, doc.escala, doc.pavimento_id) == ("armadura_viga", "V1", 50, ter.id)
    t = _textos(doc)
    assert {"1400", "60", "20", "ELEVAÇÃO", "SEÇÃO", "V1", "20/60", "P1", "P2", "P3", "P4"} <= set(t)
    assert not any("ESCALA" in x for x in t)               # o detalhe armado da viga não escreve a escala
    apoios = imp.apoios_da_viga(e, ter.id, v1)
    assert [n for *_s, n in apoios] == ["P1", "P2", "P3", "P4"]
    assert all(0.0 <= s0 < s1 <= 14.0 + 1e-9 for s0, s1, _n in apoios)


def test_pilar_secao_do_primeiro_lance(exemplo):
    _p, e = exemplo
    p1 = next(p for p in e.pilares if p.nome == "P1")
    doc = imp.de_pilar(p1, "PIL-03")
    _so_geometria(doc)
    assert (doc.tipo, doc.escala, doc.pavimento_id) == ("armadura_pilar", 25, "")
    assert {"20", "40", "P1", "1:25"} <= set(_textos(doc))
    assert dtl.chave(doc) == ("armadura_pilar", "pilar", "", "P1")


def test_fundacoes_e_muro(exemplo):
    """S3 associada 660 × 130 (1:50, maior lado > 2 m), B2 de seis estacas 310 × 190 e o muro M1, seção 160 × 250."""
    _p, e = exemplo
    fund = e.pavimentos[0]
    s3 = next(s for s in fund.sapatas if s.nome == "S3")
    doc = imp.de_sapata(e, fund.id, s3, "SAP-02")
    _so_geometria(doc)
    assert {"660", "130", "PLANTA", "S3", "(ESCALA 1:50)"} <= set(_textos(doc))
    assert dtl.chave(doc) == ("armadura_fundacao", "sapata", fund.id, "S3")
    b2 = next(b for b in fund.blocos if b.nome == "B2")
    doc = imp.de_bloco(e, fund.id, b2, "BLO-02")
    _so_geometria(doc)
    assert {"310", "190", "B2"} <= set(_textos(doc))
    assert sum(1 for o in doc.objetos if o.nivel == imp.N_ESTACA) == 6
    assert sum(1 for o in doc.objetos if o.nivel == imp.N_PILAR) == len(b2.pilares)
    (m,) = fund.muros
    (doc,) = imp.de_muro(m, "MUR-01", fund.id)
    _so_geometria(doc)
    assert {"160", "250", "SEÇÃO", "(ESCALA 1:50)", f"MURO DE ARRIMO EM {m.tipologia} H=250"} <= set(_textos(doc))
    assert dtl.chave(doc) == ("armadura_fundacao", "muro", fund.id, m.nome)


def test_muro_de_dois_trechos_um_documento_por_trecho():
    from estructo.modelo.muros import Muro
    m = Muro(nome="M7", pontos=[(0.0, 0.0), (4.0, 0.0), (4.0, 3.0)])
    assert [d.nome for d in imp.de_muro(m, "MUR-01")] == ["M7-T1", "M7-T2"]


def test_pilar_recusado_sai_com_a_secao_e_a_tarja():
    """Um lance com DimensaoInsuficiente (PIL-01) e o outro dimensionado: o pilar sai só com a seção 30 × 14 e a tarja,
    sem a armação de partida (antes, D-353), com o motivo no aviso e no documento."""
    from estructo.aplicacoes import pilares_do_modelo as pm
    from estructo.pilares.dimensoes import DimensaoInsuficiente
    from tests.test_pilar_armacao_modelo import _modelo, _resultado
    ed, p, fund, ter, es = _modelo()
    res = {(p.id, fund.id): DimensaoInsuficiente("menor dimensão 14 cm"),
           (p.id, ter.id): _resultado([(600.0, 0.0, 0.0)])}
    (doc,), avisos = pm.documentos(ed, res, es)
    _so_geometria(doc)
    assert doc.nome == "P1" and {"30", "14"} <= set(_textos(doc))
    assert doc.aplicacao["motivo"].startswith("PIL-01")
    assert any("impossível dimensionar" in a for a in avisos)
    # dimensionado nos dois lances: volta ao detalhe armado
    res[(p.id, fund.id)] = _resultado([(600.0, 0.0, 0.0)])
    (doc,), _ = pm.documentos(ed, res, es)
    assert not tj.impossivel(doc) and any(o.ferro is not None for o in doc.objetos)


def test_sapata_recusada_pelo_motor_nao_vai_a_partida(exemplo):
    from estructo.fundacoes.sapatas.calculo import ResultadoSapata
    from estructo.fundacoes.sapatas.processamento import ProcessamentoSapatas, SapataProcessada
    proj, e = exemplo
    fund = e.pavimentos[0]
    em_alavanca = {i for va in fund.vigas_alavanca for i in (va.sapata_divisa, va.equilibrio)}
    s = next(x for x in fund.sapatas if x.tipo == "Isolada" and x.id not in em_alavanca)
    item = SapataProcessada(s.id, s.nome, fund.id, resultado=ResultadoSapata(erro="geometria fora do motor"))
    assert imp.recusa_sapata(item) == "cálculo recusado (geometria fora do motor)"
    assert imp.recusa_sapata(SapataProcessada(s.id, s.nome, fund.id)) is None     # sem ações: não recusa
    proc = ProcessamentoSapatas({s.id: item})
    docs, avisos = dtl._sapatas(proj, e, proc)
    doc = next(d for d in docs if d.nome == s.nome)
    _so_geometria(doc)
    assert any(a.startswith(f"{s.nome}: impossível dimensionar") for a in avisos)
    # as outras, sem item no processamento, seguem com a de partida
    assert any(d for d in docs if d.nome != s.nome and any(o.ferro is not None for o in d.objetos))


def test_bloco_recusado(exemplo):
    from estructo.aplicacoes import blocos_do_modelo as bm
    from estructo.fundacoes.blocos.processamento import BlocoProcessado, ProcessamentoBlocos
    proj, e = exemplo
    fund = e.pavimentos[0]
    b = fund.blocos[0]
    item = BlocoProcessado(b.id, b.nome, fund.id,
                           resultado=SimpleNamespace(erro_reacoes="estaqueamento sem solução", combinacoes=[]))
    assert imp.recusa_bloco(item) == "reações: estaqueamento sem solução"
    docs, avisos = bm.documentos(e, fund, (), ProcessamentoBlocos({b.id: item}))
    doc = next(d for d in docs if d.nome == b.nome)
    _so_geometria(doc)
    assert dtl.chave(doc) == ("armadura_fundacao", "bloco", fund.id, b.nome)


def test_muro_que_nao_atende_e_impossivel(exemplo):
    proj, e = exemplo
    fund = e.pavimentos[0]
    (m,) = fund.muros
    docs, avisos = dtl._muros(proj, e, {m.id: SimpleNamespace(erro="altura fora das regras")})
    (doc,) = docs
    _so_geometria(doc)
    assert avisos == [f"{m.nome}: impossível dimensionar (cálculo recusado (altura fora das regras))"]


def test_viga_recusada_pelo_processamento(exemplo):
    """A viga que o processamento não dimensiona (VIG-01) sai com a elevação e a tarja no lugar do aviso só."""
    from estructo.aplicacoes import vigas_do_modelo as vm
    proj, e = exemplo
    ter = next(x for x in e.pavimentos if x.nome == "Térreo")
    v1 = next(v for v in ter.vigas if v.nome == "V1")
    vp = SimpleNamespace(ok=False, erro="sem apoio", nome="V1", viga_id=v1.id)
    recusadas = []
    vm._recusar(recusadas, ter, vp, imp.recusa_viga(vp))
    assert recusadas == [(ter, v1, "VIG-01: viga não dimensionada (sem apoio)")]


def test_detalhar_troca_o_detalhe_armado_pelo_impossivel_e_volta(exemplo):
    """O «Detalhar elementos» trata o detalhe «IMPOSSÍVEL DIMENSIONAR» como o do elemento. O P2 do exemplo sai em
    dois trechos de lances («P2 Lances 1 - 6» e «P2 Lances 7 - 8»): recusado, os dois detalhes gerados saem e entra o
    «P2» com a tarja; dimensionado de novo, sai o «P2» e voltam os dois trechos. Um desfazer só em cada passo."""
    import copy
    from estructo.modelo import comandos as cm
    proj, e = exemplo
    e = copy.deepcopy(e)
    p2 = next(p for p in e.pilares if p.nome == "P2")
    # a vertical em 1:35 (o padrão até a D-1352): em 1:50 a prumada do P2 cabe num trecho só
    from estructo.modelo import Criterio
    proj = copy.copy(proj)
    proj.criterios = list(proj.criterios) + [Criterio("pilares_escala_elevacao", "1:35", "edifício", e.id)]
    armados, _ = dtl.gerar(proj, e, ("pilares",))
    cm.aplicar(e, dtl.detalhar(proj, e, ("pilares",), docs=armados, avisos=[]).diferenca)
    nomes = sorted(d.nome for d in e.documentos if d.nome.split(" ")[0] == "P2")
    assert nomes == ["P2 Lances 1 - 6", "P2 Lances 7 - 8"]
    outros = [d for d in armados if d.nome.split(" ")[0] != "P2"]
    res = dtl.detalhar(proj, e, ("pilares",), docs=outros + [imp.de_pilar(p2, "PIL-03")], avisos=[])
    assert res.novos == ["P2"] and sorted(res.divididos) == nomes and not res.sem_elemento
    cm.aplicar(e, res.diferenca)
    (doc,) = [d for d in e.documentos if d.nome.split(" ")[0] == "P2"]
    assert tj.impossivel(doc)
    res = dtl.detalhar(proj, e, ("pilares",), docs=armados, avisos=[])
    assert sorted(res.novos) == nomes and res.divididos == ["P2"]


def test_lajes_recusadas_na_planta():
    """A faixa vai na caixa do contorno de cada laje recusada, em cada planta do pavimento."""
    from estructo.aplicacoes import laje_desenho as ld
    from estructo.desenho import documento as dd
    laje = SimpleNamespace(id="l1", contorno=[(0.0, 0.0), (4.0, 0.0), (4.0, 3.0), (0.0, 3.0)])
    pav = SimpleNamespace(lajes=[laje])
    docs = [dd.DocumentoDesenho(tipo="armadura_laje", nome=n, escala=50) for n in ("positiva", "negativa")]
    ld._tarjar_recusadas(docs, pav, [SimpleNamespace(laje_id="l1", nome="L1")])
    for d in docs:
        pts = _faixa(d).pontos
        assert (sum(p[0] for p in pts) / 4, sum(p[1] for p in pts) / 4) == pytest.approx((2.0, 1.5))
        assert d.aplicacao["impossiveis"] == ["L1"]


def _ancora(doc, texto):
    an = next(o.anotacao for o in doc.objetos if o.anotacao is not None and o.anotacao.texto == texto)
    return tuple(map(float, an.pontos[0])), float(an.altura_texto)


def _contorno(doc):
    pts = [p for o in doc.objetos if o.nivel == imp.N_CONTORNO for p in o.primitiva.pontos]
    return min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts)


def test_titulo_e_escala_na_posicao_do_detalhe_armado(exemplo):
    """07/12/2026 (Eng. Rodrigo): «mantenha o título e escala na posição original do elemento». Oráculo à mão, das
    rotinas do detalhe armado: sapata e bloco com o nome em cima e a escala entre parênteses embaixo, à esquerda e acima
    do desenho (t = 2 mm; sapata: escala a 1,5·t e nome a 3,3·t + 1 mm; bloco: escala de 3 mm a 1,5·t e nome a 4·t);
    viga com o nome e «b/h» acima da elevação, sem escala; pilar com o nome em cima e «1:25» embaixo da seção; muro com
    «(ESCALA)», «<trecho>  L = <c> cm» e «MURO DE ARRIMO EM <tipologia> H=<H>» de baixo para cima."""
    _p, e = exemplo
    fund = e.pavimentos[0]
    s3 = next(s for s in fund.sapatas if s.nome == "S3")
    doc = imp.de_sapata(e, fund.id, s3, "SAP-02")
    mm = doc.escala / 1000.0
    (xe, ye), he = _ancora(doc, "(ESCALA 1:50)")
    (xn, yn), hn = _ancora(doc, "S3")
    assert (he, hn) == (2.0, 4.0) and xe == pytest.approx(xn)
    assert yn - ye == pytest.approx((3.3 - 1.5) * 2.0 * mm + 1.0 * mm)
    assert ye > _ancora(doc, "PLANTA")[0][1]               # acima do subtítulo e do desenho
    b2 = next(b for b in fund.blocos if b.nome == "B2")
    doc = imp.de_bloco(e, fund.id, b2, "BLO-02")
    mm = doc.escala / 1000.0
    (xe, ye), he = _ancora(doc, "(ESCALA 1:50)")
    (xn, yn), _hn = _ancora(doc, "B2")
    (xp, yp), hp = _ancora(doc, "PLANTA")
    x0, _y0, _x1, y1 = _contorno(doc)
    assert he == hp == 3.0 and xp == pytest.approx(x0)    # «PLANTA» na face esquerda da forma
    assert yn - ye == pytest.approx(2.5 * 2.0 * mm) and ye >= yp + hp * mm and yp > y1
    ter = next(x for x in e.pavimentos if x.nome == "Térreo")
    v1 = next(v for v in ter.vigas if v.nome == "V1")
    doc = imp.de_viga(v1, "VIG-03", ter.id, edificio=e)
    (xn, yn), hn = _ancora(doc, "V1")
    (xs, ys), hs = _ancora(doc, "20/60")
    x0, _y0, _x1, y1 = _contorno(doc)
    assert hn == 4.0 and hs == 3.0 and ys == pytest.approx(yn) and xs > xn and yn > y1
    p1 = next(p for p in e.pilares if p.nome == "P1")
    doc = imp.de_pilar(p1, "PIL-03")
    x0, y0, _x1, y1 = _contorno(doc)
    assert _ancora(doc, "P1")[0][1] > y1 and _ancora(doc, "1:25")[0][1] < y0
    (m,) = fund.muros
    (doc,) = imp.de_muro(m, "MUR-01", fund.id)
    linhas = ("(ESCALA 1:50)", f"{m.nome}  L = 1600 cm", f"MURO DE ARRIMO EM {m.tipologia} H=250")
    ys = [_ancora(doc, t)[0][1] for t in linhas]
    assert ys == sorted(ys) and ys[0] > _contorno(doc)[3]
