"""P.3e: transformar linha em ferro. Oráculos: pontos e comprimentos à mão."""
import pytest

from estructo.desenho import barra as br
from estructo.desenho import comandos_documento as cd
from estructo.desenho import documento as dd
from estructo.desenho import ferro_desenho as fdz
from estructo.desenho.detalhes_tipicos import Primitiva


def _doc():
    doc = dd.DocumentoDesenho(niveis=[dd.NivelDesenho(1, "Geral"), dd.NivelDesenho(4, "Ferros")])
    doc.objetos = [
        dd.ObjetoDesenho(4, Primitiva("Linha", [(0.0, 0.0), (2.0, 0.0)]), id="L"),
        dd.ObjetoDesenho(1, Primitiva("Polilinha", [(0.0, 1.0), (1.0, 1.0), (1.0, 1.5)]), id="P"),
        dd.ObjetoDesenho(1, Primitiva("Polilinha", [(3, 0), (3.2, 0), (3.2, 0.5), (3, 0.5)], fechada=True), id="F"),
        dd.ObjetoDesenho(1, Primitiva("Círculo", [(5.0, 0.0)], raio=0.1), id="C"),
    ]
    doc.objetos.append(dd.ObjetoDesenho(1, ferro=fdz.Ferro(pontos=[(0, 5), (1, 5)], marca=3), id="X"))
    return doc


def test_linha_e_polilinha_viram_ferros_no_lugar():
    # mesma posição na lista, mesmo id e nível; marcas seguintes à maior do documento (3): 4 e 5
    doc = _doc()
    h = cd.HistoricoDocumento(doc)
    h.executar(cd.linha_em_ferro(doc, ["L", "P"], bitola=10.0, aco="50A"))
    l, p = doc.objetos[0], doc.objetos[1]
    assert (l.id, l.nivel, l.primitiva, l.ferro.pontos, l.ferro.marca) == ("L", 4, None, [(0.0, 0.0), (2.0, 0.0)], 4)
    assert p.ferro.marca == 5 and p.ferro.pontos == [(0.0, 1.0), (1.0, 1.0), (1.0, 1.5)]
    # o L de 1,0 + 0,5 ø10: externas 1,51 m (o mesmo oráculo da P.3a)
    assert br.comprimento(fdz.barra_de(p.ferro), "externas") == pytest.approx(1.51)
    assert not l.ferro.ganchos_no_eixo and l.ferro.tipo == "generico" and l.ferro.uso == "longitudinal"
    h.desfazer()
    assert doc.objetos[0].primitiva is not None and doc.objetos[0].ferro is None


def test_polilinha_fechada_vira_estribo_generico_fechado():
    doc = _doc()
    cd.aplicar(doc, cd.linha_em_ferro(doc, ["F"], bitola=5.0, aco="60A"))      # fechada: estribo sem pedir
    f = doc.objetos[2].ferro
    assert f.fechada and f.uso == "estribo"
    # 0,20 × 0,50 no eixo, ø5 CA-60 estribo: externas 1,42 m (P.3a)
    assert br.comprimento(fdz.barra_de(f), "externas") == pytest.approx(1.42)


def test_recusas():
    doc = _doc()
    for ids, kw in ((["C"], {}), (["X"], {}), (["L"], {"bitola": 11.0}), ([], {})):
        with pytest.raises(cd.ComandoRecusado):
            cd.linha_em_ferro(doc, ids, **{"bitola": 10.0, **kw})
    # polilinha que volta sobre si (180°) não é barra
    doc.objetos.append(dd.ObjetoDesenho(1, Primitiva("Polilinha", [(0, 7), (1, 7), (0.5, 7)]), id="V"))
    with pytest.raises(cd.ComandoRecusado):
        cd.linha_em_ferro(doc, ["V"], bitola=10.0)
