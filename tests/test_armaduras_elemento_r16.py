"""R.16: «Abrir editor de armaduras» no botão direito: o desenho certo de cada elemento.

Oráculo: o elemento e o desenho dele são contados pelo modelo (o nome, o pavimento e o id gravado pelo detalhamento), nunca pela
própria busca."""
from __future__ import annotations

from types import SimpleNamespace as NS

import pytest

from estructo import detalhe_do_elemento as de
from estructo.aplicacoes import detalhar as dtl
from estructo.desenho.documento import DocumentoDesenho
from estructo.modelo import comandos as cm
from estructo.modelo.barras_metalicas import BarraMetalica


def _doc(tipo_doc, nome, pav="", /, **ap):
    return DocumentoDesenho(tipo=tipo_doc, nome=nome, pavimento_id=pav, aplicacao=ap)


def _nomes(e, tipo, obj, pav="", aqui=""):
    return [d.nome for d in de.documentos(e, tipo, obj, pav, aqui)]


@pytest.fixture(scope="module")
def exemplo():
    """O edifício-exemplo das fundações com os detalhes de fundações, escada e muro gravados."""
    import tools.exemplo_3d as ex
    p = ex.projeto_exemplo()
    e = p.edificios[0]
    cm.aplicar(e, dtl.detalhar(p, e, ("blocos", "sapatas", "escadas", "muros")).diferenca)
    return NS(p=p, e=e)


def test_fundacoes_escada_e_muro_abrem_o_proprio_desenho(exemplo):
    e, vistos = exemplo.e, 0
    for pav in e.pavimentos:
        em_alavanca = {i: va.nome for va in pav.vigas_alavanca for i in (va.sapata_divisa, va.equilibrio)}
        for tipo, lista in (("Sapata", pav.sapatas), ("BlocoEstacas", pav.blocos), ("VigaAlavanca", pav.vigas_alavanca),
                            ("Escada", pav.escadas), ("Muro", pav.muros)):
            for obj in lista:
                t, onde, quem = de.dono(e, tipo, pav.id, obj)
                assert _nomes(e, t, quem, onde)[0] == em_alavanca.get(obj.id, obj.nome)      # a da alavanca sai com ela
                vistos += 1
    assert vistos == 14                                             # 8 sapatas, 3 blocos, 1 alavanca, 1 escada e 1 muro


def test_viga_e_laje_do_pavimento_certo():
    from tools.exemplo_3d import edificio_exemplo
    e = edificio_exemplo()
    for pav in e.pavimentos:
        for face in ("negativa", "positiva"):                       # a planta leva o nome do pavimento, não o da laje
            e.documentos.append(_doc("armadura_laje", f"{pav.nome} - Armadura {face}", pav.id, tipo="laje", face=face,
                                     lajes=[la.id for la in pav.lajes]))
        for v in pav.vigas:
            e.documentos.append(_doc("armadura_viga", v.nome, pav.id, tipo="viga", viga_id=v.id))
    for pav in e.pavimentos:
        for v in pav.vigas:
            docs = de.documentos(e, "Viga", v, pav.id)
            assert [d.aplicacao["viga_id"] for d in docs] == [v.id]                          # V1 existe em 4 plantas
        for la in pav.lajes:
            assert {d.pavimento_id for d in de.documentos(e, "Laje", la, pav.id)} == {pav.id}


def test_grupo_de_iguais_antes_do_proprio_e_lance_do_pavimento():
    from tools.exemplo_3d import edificio_exemplo
    e = edificio_exemplo()
    p1, p4 = (next(p for p in e.pilares if p.nome == n) for n in ("P1", "P4"))
    baixo, alto = e.pavimentos[1].id, e.pavimentos[-1].id
    e.documentos += [
        _doc("forma_pre_moldado", "P4", tipo="peca_pre_moldada"),
        _doc("armadura_pilar", "P4", tipo="pilar"),
        _doc("armadura_pilar", "P1=P4 Lances 1 - 3", tipo="pilar", lances=[{"lance": baixo}, {"lance": f"{baixo}#2"}]),
        _doc("armadura_pilar", "P1=P4 Lance 4", tipo="pilar_lance", lances=[{"lance": f"{alto}#1"}]),
        _doc("armadura_pilar", "P10", tipo="pilar"), _doc("puncao", "P1", baixo, tipo="puncao", pilar_id=p1.id)]
    assert _nomes(e, "Pilar", p4, aqui=baixo) == ["P1=P4 Lances 1 - 3", "P1=P4 Lance 4", "P4"]
    assert _nomes(e, "Pilar", p1, aqui=alto) == ["P1=P4 Lance 4", "P1=P4 Lances 1 - 3"]


def test_piscina_cortina_e_broca_pelos_desenhos_do_calculo():
    from test_estaca_broca import _importar, _pilar
    from test_cortina_p6h5 import _caso
    from test_reservatorio_rs3_calculadora import _edificio

    from estructo.modelo import Projeto
    from estructo.modelo import comandos_reservatorio as cr
    from estructo.modelo import modelos_reservatorio as mr
    e, pav = _edificio()
    cm.aplicar(e, cr.lancar(e, pav.id, mr.modelo("Enterrado, 1 célula"), (0.0, 0.0)))
    cm.aplicar(e, dtl.detalhar(Projeto(edificios=[e]), e, ("piscinas",)).diferenca)
    pis = pav.piscinas[0]
    parede = next(x for x in pav.paredes if x.id == pis.paredes[0])
    assert de.dono(e, "Parede", pav.id, parede) == ("Piscina", pav.id, pis)
    docs = de.documentos(e, "Piscina", pis, pav.id)
    assert docs and all(d.aplicacao["piscina"] == pis.nome and d.tipo != "forma_piscina" for d in docs)
    proj, ed, c = _caso(diametro=0.60, espacamento=0.45, altura_escavacao=4.0)
    cm.aplicar(ed, dtl.detalhar(proj, ed, ("cortinas",)).diferenca)
    onde = next(p.id for p in ed.pavimentos if c in p.cortinas)
    assert {"CE1 ESTACAS", "CE1 VIGA DE COROAMENTO"} <= set(_nomes(ed, "CortinaEstacas", c, onde))
    eb, _ = _importar()
    cm.aplicar(eb, dtl.detalhar(Projeto(edificios=[eb]), eb, ("brocas",)).diferenca)
    assert _nomes(eb, "Pilar", _pilar(eb, "P905")) == ["PB4=PB5"]                             # o pilar marcado como broca


def test_peca_de_aco_so_pelo_id_e_o_furo_na_viga():
    from tools.exemplo_3d import edificio_exemplo

    from estructo.modelo import elementos as el
    e = edificio_exemplo()
    a, b = e.pavimentos[1], e.pavimentos[2]
    v1a, v1b = a.vigas[0], b.vigas[0]
    assert v1a.nome == v1b.nome                                                               # o nome se repete
    furo = el.FuroViga(viga_id=v1a.id)
    a.furos_viga.append(furo)
    assert de.dono(e, "FuroViga", a.id, furo) == ("Viga", a.id, v1a)
    assert not de.de_aco(v1a) and de.tipos_de_detalhe("Viga", v1a) == ("vigas",)
    barra = BarraMetalica()
    for v in (v1a, v1b):
        v.perfil = "W 200 x 15,0"
    e.documentos += [_doc("estrutura_metalica", "V-1", tipo="estrutura_metalica", elementos=[v1b.id], pecas=["V1"]),
                     _doc("estrutura_metalica", "TR-1", tipo="estrutura_metalica", elementos=[barra.id]),
                     _doc("estrutura_metalica", v1a.nome, tipo="estrutura_metalica")]
    assert de.tipos_de_detalhe("Viga", v1b) == (de.METALICAS,) == de.tipos_de_detalhe("BarraMetalica", barra)
    assert _nomes(e, "Viga", v1b, b.id) == ["V-1"] and _nomes(e, "Viga", v1a, a.id) == []
    assert _nomes(e, "BarraMetalica", barra) == ["TR-1"]
    pilar = e.pilares[0]
    pilar.lances[0].perfil = "HP 200 x 53"
    assert not de.de_aco(pilar)                                                               # misto: ainda tem concreto armado


# ------------------------------------------------------------------------------------------------------------- telas
@pytest.fixture
def janela(qtbot, monkeypatch):
    pytest.importorskip("PySide6")
    from estructo.modelo import Obra, Projeto
    from estructo_ui.janela_principal import JanelaPrincipal
    from tools.exemplo_3d import edificio_exemplo
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    e = edificio_exemplo()
    j.definir_projeto(Projeto(obra=Obra("X", autores=["A"]), edificios=[e]))
    monkeypatch.setattr(j, "_edificio_de_trabalho", lambda: e)
    monkeypatch.setattr(j, "processar_global", lambda *a, **k: pytest.fail("não devia processar"))
    j.abertos = []
    monkeypatch.setattr(j, "abrir_detalhe", j.abertos.append)
    return NS(j=j, e=e)


def _acao(menu):
    return next((a for a in menu.actions() if a.objectName() in ("abrirArmaduras", "editarConjunto")), None)


def test_opcao_na_planta_e_no_3d_abre_o_desenho(janela, qtbot):
    from estructo_ui.vista3d.widget import Vista3D
    j, e = janela.j, janela.e
    pav = next(p for p in e.pavimentos if p.vigas)
    viga, laje = pav.vigas[0], pav.lajes[0]
    vista = Vista3D(j, False)
    qtbot.addWidget(vista)
    e.documentos += [_doc("armadura_viga", viga.nome, pav.id, tipo="viga", viga_id=viga.id),
                     _doc("armadura_laje", "Planta", pav.id, tipo="laje", lajes=[laje.id])]
    for k, obj in enumerate((viga, laje)):
        j._selecionar_do_3d_agora({obj.id})
        for menu in (j.menu_da_planta(None, obj.id), j.menu_do_3d(vista, obj.id)):
            a = _acao(menu)
            assert a.text() == "Abrir editor de armaduras" and a.isEnabled()
        a.trigger()
        assert j.abertos[-1] == e.documentos[k].id
    j._selecionar_do_3d_agora({viga.id, laje.id})
    assert not _acao(j.menu_da_planta(None, viga.id)).isEnabled()                             # um elemento por vez


def test_sem_desenho_detalha_so_o_pavimento_ou_diz_o_motivo(janela, monkeypatch):
    j, e = janela.j, janela.e
    pav = next(p for p in e.pavimentos if p.vigas)
    viga, pedidos, avisos = pav.vigas[0], [], []

    def detalhar(tipos, pavimentos=None):
        pedidos.append((tipos, pavimentos))
        return NS(avisos=[f"Vigas: {viga.nome}: seção insuficiente", f"Vigas: {viga.nome}0: outra"])
    monkeypatch.setattr(j, "detalhar_elementos", detalhar)
    monkeypatch.setattr("PySide6.QtWidgets.QMessageBox.information", lambda *a: avisos.append(a[2]))
    assert not j.abrir_armaduras_do_elemento(viga.id)
    assert pedidos == [(["vigas"], frozenset({pav.id}))] and not j.abertos
    assert "seção insuficiente" in avisos[0] and "outra" not in avisos[0]


def test_pilar_sem_processamento_e_dimensionado_antes(janela, monkeypatch):
    j, e = janela.j, janela.e
    pilar, ordem = e.pilares[0], []
    monkeypatch.setattr(j, "processar_global", lambda *a, **k: ordem.append("processar"))      # cancelado
    monkeypatch.setattr(j, "detalhar_elementos", lambda *a, **k: ordem.append("detalhar"))
    assert not j.abrir_armaduras_do_elemento(pilar.id) and ordem == ["processar"]


def test_detalhar_de_verdade_as_vigas_do_pavimento(janela):
    j, e = janela.j, janela.e
    pav = next(p for p in e.pavimentos if p.nome == "Reservatório")
    viga = pav.vigas[-1]
    assert j.abrir_armaduras_do_elemento(viga.id)
    assert {d.pavimento_id for d in e.documentos} == {pav.id} and len(e.documentos) == len(pav.vigas)
    assert next(d for d in e.documentos if d.id == j.abertos[-1]).aplicacao["viga_id"] == viga.id


def test_peca_de_aco_no_menu(janela, monkeypatch):
    from estructo_ui.principal.armaduras_elemento import SEM_FABRICACAO
    j, e = janela.j, janela.e
    viga = next(p for p in e.pavimentos if p.vigas).vigas[0]
    viga.perfil = "W 200 x 15,0"
    j._selecionar_do_3d_agora({viga.id})
    monkeypatch.setattr(j, "_ha_fabricacao", lambda: False)
    a = _acao(j.menu_da_planta(None, viga.id))
    assert a.text() == "Editar desenho do conjunto" and not a.isEnabled() and a.toolTip() == SEM_FABRICACAO
    assert not j.abrir_armaduras_do_elemento(viga.id)
    monkeypatch.setattr(j, "_ha_fabricacao", lambda: True)
    e.documentos.append(_doc("estrutura_metalica", "V-1", tipo="estrutura_metalica", elementos=[viga.id]))
    _acao(j.menu_da_planta(None, viga.id)).trigger()
    assert j.abertos == [e.documentos[-1].id]
