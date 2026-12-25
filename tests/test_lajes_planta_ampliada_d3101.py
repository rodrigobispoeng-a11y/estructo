"""D-3101: a planta de lajes que não cabe na folha é recortada na região das lajes, e as protendidas estreitas saem em planta à parte.

Oráculo: área útil da A1 com a coluna de notas = 606 × 554 mm (contas em `test_lajes_escala_que_cabe_d1478`)."""
from types import SimpleNamespace

from estructo.aplicacoes import detalhar as dt
from estructo.aplicacoes import laje_desenho as ld
from estructo.desenho import documento as dd
from estructo.desenho.detalhes_tipicos import Primitiva
from estructo.desenho import verificacao as vf


def _pav(**lajes):
    ls = [SimpleNamespace(id=n, contorno=[(x0, y0), (x1, y0), (x1, y1), (x0, y1)]) for n, (x0, y0, x1, y1) in lajes.items()]
    return SimpleNamespace(lajes=ls, vigas=[], aberturas=())


def _lps(pav, *protendidas):
    return [SimpleNamespace(laje_id=la.id, nome=la.id, passiva_rpus=object() if la.id in protendidas else None) for la in pav.lajes]


# L1 grande (25 × 34 m); ao lado dela a L2 (8 × 7 m) e, encostada na L2, a L3 de 1,5 m
CASO = dict(L1=(0, 0, 25, 34), L2=(25.2, 0, 33.2, 7), L3=(28.7, 7.2, 30.2, 11.5))


def test_a_estreita_sai_com_a_vizinha_que_cabe():
    """L3: 1,5 m = 20 mm em 1:75 (< 35 mm). Com a L2, 8 × 11,5 m = 160 × 230 mm em 1:50, cabe; com a L1, 34 m = 680 mm > 554, não."""
    pav = _pav(**CASO)
    assert [lp.nome for lp in ld.lajes_da_planta_ampliada(pav, _lps(pav, "L1", "L2", "L3"), 75, 50)] == ["L2", "L3"]


def test_nada_a_parte_na_escala_pedida_ou_sem_protendida_estreita():
    pav = _pav(**CASO)
    assert ld.lajes_da_planta_ampliada(pav, _lps(pav, "L1", "L2", "L3"), 50, 50) == []
    assert ld.lajes_da_planta_ampliada(pav, _lps(pav, "L1", "L2"), 75, 50) == []           # a estreita é de concreto armado comum


def test_pedacos_do_recorte_tem_ids_diferentes():
    """Uma linha em U cortada pela janela vira dois pedaços; com o mesmo id o DXF recusava a planta."""
    o = dd.ObjetoDesenho(nivel=ld.N_FORMA, primitiva=Primitiva("Polilinha", [(1.0, 5.0), (1.0, -5.0), (2.0, -5.0), (2.0, 5.0)]))
    objetos = [o]
    ld._recortar(objetos, [], (0.0, 0.0, 3.0, 3.0))
    assert len(objetos) == 2 and len({q.id for q in objetos}) == 2


def _doc(nome, lajes, ampliada=False):
    a = {"tipo": ld.TIPO, "face": "inferior", "lajes": lajes}
    if ampliada:
        a[ld.AMPLIADA] = ", ".join(lajes)
    return dd.DocumentoDesenho(tipo="armadura_laje", nome=nome, aplicacao=a, pavimento_id="p", verificacao=vf.GERADA)


def test_planta_a_parte_que_nao_sai_mais_nao_conta_o_aco_duas_vezes():
    antiga = _doc("T - Armadura positiva (L2, L3)", ["L2", "L3"], True)
    assert dt._planta_ampliada_refeita(antiga, [_doc("T - Armadura positiva", ["L1", "L2", "L3"])])
    assert not dt._planta_ampliada_refeita(antiga, [_doc("T - Armadura positiva", ["L1"])])


def test_planta_editada_com_as_lajes_que_foram_para_a_planta_a_parte_leva_aviso():
    editada, res = _doc("T - Armadura positiva", ["L1", "L2", "L3"]), SimpleNamespace(avisos=[])
    editada.verificacao = "Editada"
    novos = [_doc("T - Armadura positiva", ["L1"]), _doc("T - Armadura positiva (L2, L3)", ["L2", "L3"], True)]
    dt._avisar_lajes_nas_duas_plantas({editada.id: editada}, novos, [], [], res)
    assert len(res.avisos) == 1 and "L2, L3" in res.avisos[0]
    refeita = SimpleNamespace(id=editada.id, depois=novos[0])
    res.avisos = []
    dt._avisar_lajes_nas_duas_plantas({editada.id: editada}, novos, [refeita], [], res)
    assert res.avisos == []


def test_a_conferencia_junta_a_planta_a_parte():
    from estructo.conferencia import lajes as cl
    docs = [_doc("T - Armadura positiva", ["L1"]), _doc("T - Armadura positiva (L2)", ["L2"], True)]
    for d, n in zip(docs, ("L1", "L2")):
        d.aplicacao["lajes_3d"] = [{"id": n}]
    junto = cl.plantas_de_lajes(SimpleNamespace(documentos=docs))["p"]["inferior"]
    assert set(cl._lajes_do_doc(junto)) == {"L1", "L2"} and len(docs[0].aplicacao["lajes_3d"]) == 1
