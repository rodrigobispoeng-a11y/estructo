"""GD.25 (24/12/2026): o lugar das tabelas entre os objetos dos detalhes, na folha das vigas protendidas, usa os cantos de
cada desenho contados uma vez por documento. Oráculo: a conta por objeto de antes, escrita aqui."""
from estructo.desenho import colisao_textos as ct
from estructo.desenho import detalhes_tipicos as dt
from estructo.desenho import documento as dd
from estructo.desenho import folha as fl
from estructo.desenho import relacao_prancha as rp
from estructo.modelo import elementos as el
from estructo.modelo.emissao import VistaFolha


def _documento():
    anotacao = el.DesenhoPlanta("Texto", nome="T1", pontos=[(0.5, 0.7)], texto="12 N1 Ø10")
    return dd.DocumentoDesenho(tipo="viga", nome="V1", escala=50, niveis=[dd.NivelDesenho(1, "Geral")], objetos=[
        dd.ObjetoDesenho(1, dt.Primitiva("Linha", [(0.0, 0.0), (3.0, 0.5)])),
        dd.ObjetoDesenho(1, dt.Primitiva("Polilinha", [(2.0, -1.0), (1.0, 2.0), (1.5, 0.0)])),
        dd.ObjetoDesenho(1, anotacao=anotacao)])


def _de_antes(vista, doc):
    saida = []
    for o in doc.visiveis():
        b = dd.caixa_objeto(o)
        a, z = fl.para_papel(vista, b[:2]), fl.para_papel(vista, b[2:])
        saida.append((min(a[0], z[0]), min(a[1], z[1]), max(a[0], z[0]), max(a[1], z[1])))
    for t in ct.textos_e_linhas(doc)[0]:
        pts = [fl.para_papel(vista, q) for q in t[1]]
        saida.append((min(q[0] for q in pts), min(q[1] for q in pts), max(q[0] for q in pts), max(q[1] for q in pts)))
    return saida


def test_caixas_iguais_e_contadas_uma_vez(monkeypatch):
    doc = _documento()
    contas = []
    original = rp._cantos_dos_objetos
    monkeypatch.setattr(rp, "_cantos_dos_objetos", lambda d: contas.append(1) or original(d))
    vistas = [VistaFolha("f", doc.id, n, pos) for n, pos in ((50, (10, 20)), (50, (200, 35)), (25, (80, 90)))]
    with fl.memoria():
        for v in vistas:                                # a mesma conta em cada lugar e em cada escala
            assert rp.caixas_dos_objetos(v, doc) == _de_antes(v, doc) != []
        assert len(contas) == 1
        doc.objetos = doc.objetos[:1]                   # o desenho editado: contado de novo
        assert rp.caixas_dos_objetos(vistas[0], doc) == _de_antes(vistas[0], doc)
        assert len(contas) == 2
