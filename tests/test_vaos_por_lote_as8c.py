"""AS.8c: cada vão da viga e cada lance do pilar na cor do lote dele, no 3D do edifício, na planta e na vista de trabalho.

Conferência à mão no galpão da MET.20c: V1 da cobertura, de x = 0 a x = 12 m, com pilar em x = 6 m. O primeiro vão tem o meio em x = 3 m e o
segundo em x = 9 m; a troca de cor é no eixo do pilar do meio.
"""
from __future__ import annotations

import numpy as np
import pytest
from test_listas_lotes_aco_as8 import _definir, _por, galpao  # noqa: F401
from test_lotes_no_3d_as8b import _cor

from estructo.aplicacoes import cores_aco as ca
from estructo.aplicacoes import estrutura_3d as e3
from estructo.aplicacoes import listas_aco as li
from estructo.cena3d import Cena3D


@pytest.fixture
def dividida(galpao):  # noqa: F811
    """A V1 da cobertura com o primeiro vão no Lote 1 e o segundo no Lote 2; o resto, sem lote."""
    p, e, h = galpao
    alto = max(e.pavimentos, key=lambda x: x.cota).nome
    v1 = sorted(_por(li.pecas(e), nome="V1", pavimento=alto), key=lambda x: x.centro[0])
    _definir(h, e, v1[:1], lote="Lote 1")
    _definir(h, e, v1[1:], lote="Lote 2")
    return p, e, h, v1[0].ids[0]


def _meio_x(t) -> float:
    return (t.caixa[0] + t.caixa[3]) / 2


def _por_x(p, viga) -> dict[int, str]:
    return {round(_meio_x(t)): t.valor for t in p.trechos[viga]}


def test_vao_no_lote_dele(dividida):
    _p, e, h, viga = dividida
    p = ca.pintura(e, ca.LOTE)
    assert _por_x(p, viga) == {3: "Lote 1", 9: "Lote 2"} and set(p.trechos) == {viga}
    linhas = ca.classes(e, ca.LOTE, p.por_solido)
    assert [c.rotulo for c in linhas] == ["Lote 1", "Lote 2", "Sem lote"]                 # sem a cor de «lotes diferentes»
    assert p.contar() == {"=Lote 1": 1, "=Lote 2": 1, ca.SEM: len(p.valores) - 1}
    assert p.contar({viga}) == {"=Lote 1": 1, "=Lote 2": 1}
    cores = ca.cores(p.por_solido, linhas)
    assert viga not in cores and [cores[t.solido] for t in p.trechos[viga]] == [ca.CORES[0], ca.CORES[1]]
    _definir(h, e, _por(li.pecas(e), nome="V1"), lote="Lote 1")
    assert not ca.pintura(e, ca.LOTE).trechos


def test_viga_que_anda_leva_os_vaos(dividida):
    """Depois da edição vale a regra da lista: as peças de cada vão continuam no lote delas."""
    _p, e, _h, viga = dividida
    v = next(v for pav in e.pavimentos for v in pav.vigas if v.id == viga)
    v.pontos = [(x, y + 0.02) for x, y in v.pontos]
    assert _por_x(ca.pintura(e, ca.LOTE), viga) == {3: "Lote 1", 9: "Lote 2"}
    v.pontos = v.pontos[::-1]                                  # invertida: quem manda é o lugar
    assert _por_x(ca.pintura(e, ca.LOTE), viga) == {3: "Lote 1", 9: "Lote 2"}


def test_a_mesma_divisao_da_lista(dividida):
    _p, e, _h, viga = dividida
    da_lista = {round(x.centro[0]): x.lote for x in li.pecas(e) if viga in x.ids}
    assert _por_x(ca.pintura(e, ca.LOTE), viga) == da_lista


def test_chapa_soldada_no_vao(dividida):
    """A chapa soldada na mesa do segundo vão sai da fábrica com ele: tem a cor dele, como na lista."""
    from estructo.modelo import pecas_soldadas as ps
    _p, e, _h, viga = dividida
    for x, lote in ((3.0, "Lote 1"), (9.0, "Lote 2")):
        c = ps.ChapaMetalica(nome=f"CH{x}", origem=(x, -0.05, 7.005), v=(0.0, 1.0, 0.0), contorno=[(0.0, 0.0), (0.1, 0.0), (0.1, 0.1), (0.0, 0.1)])
        e.chapas_metalicas.append(c)
        e.soldas_metalicas.append(ps.SoldaMetalica(principal=viga, secundarias=[c.id]))
        p = ca.pintura(e, ca.LOTE)
        assert ca.valores(e, ca.LOTE)[c.id] == {"Lote 1", "Lote 2"} and p.valores[c.id] == {lote} and c.id not in p.trechos
        assert [q.lote for q in li.pecas(e) if c.id in q.ids] == [lote]
    assert _por_x(p, viga) == {3: "Lote 1", 9: "Lote 2"}


# --- pilar com emenda ---------------------------------------------------------------------------------------------------
def test_lance_no_lote_da_peca_dele():
    """Emendas em 6,5 e 12,5 m: centros guardados em 3,25, 9,5 e 13,75 m; lances de 3 m com o meio em 1,5, 4,5, 7,5, 10,5 e 13,5 m."""
    from types import SimpleNamespace

    from estructo.modelo.lotes_aco import OrganizacaoMetalica
    lances = [SimpleNamespace(id=f"p:n{k}:1", caixa=(0.0, 0.0, 3.0 * k, 0.2, 0.2, 3.0 * k + 3.0)) for k in range(5)]
    o = OrganizacaoMetalica(lotes={"p#1": "A", "p#2": "B", "p#3": "C"}, lugares={"p": [[0.1, 0.1, 3.25], [0.1, 0.1, 9.5], [0.1, 0.1, 13.75]]})
    pecas, trechos = ca._dos_lances(o, ca.LOTE, "p", lances, [6.5, 12.5])  # noqa: SLF001
    assert [t.valor for t in trechos] == ["A", "A", "B", "B", "C"]
    assert [round(t.caixa[5], 6) for t in pecas] == [6.5, 12.5, 15.0]


def test_emenda_que_muda_de_lugar():
    """Pilar de 18 m, com fornecimento de 12 m: emenda 0,50 m acima do nível 9. Com a fundação 3 m abaixo ela desce para 6,5 m, e os lances
    de 6 a 9 e de 9 a 12 m passam ao lote da peça de cima, como na lista."""
    from estructo.modelo import Edificio, Obra, Pavimento, Projeto, adicionar_edificio
    from estructo.modelo import comandos as cm
    from estructo.modelo import elementos as el
    from estructo.modelo import pre_moldado as pm
    e = Edificio(nome="Torre", tipo_estrutura=pm.METALICA, pavimentos=[Pavimento("Fundação", 0.0, 1.0, "Fundação"), *(
        Pavimento(f"N{k}", 3.0 * k, 3.0, "Tipo" if k < 6 else "Cobertura") for k in range(1, 7))])
    p = Projeto(obra=Obra("Torre", autores=["A"]))
    adicionar_edificio(p, e)
    pilar = el.Pilar(nome="P1", x=0.0, y=0.0, nasce_pavimento_id=e.pavimentos[0].id, morre_pavimento_id=e.pavimentos[-1].id)
    pilar.lances = [el.LancePilar(x.id, perfil="HP 250 × 62,0") for x in e.pavimentos[1:]]
    e.pilares.append(pilar)
    h = cm.Historico(p)
    baixo, alto = sorted(li.pecas(e), key=lambda x: x.centro[2])
    _definir(h, e, [baixo], lote="A")
    _definir(h, e, [alto], lote="B")

    def do_topo() -> dict[int, str]:
        return {round(t.caixa[5]): t.valor for t in ca.pintura(e, ca.LOTE).trechos[pilar.id]}
    assert do_topo() == {z: _na_lista(e, z - 1.5) for z in (3, 6, 9, 12, 15, 18)}
    antes = do_topo()
    e.pavimentos[0].cota = -3.0
    assert do_topo() == {z: _na_lista(e, z - (3.0 if z == 3 else 1.5)) for z in (3, 6, 9, 12, 15, 18)} != antes


def _na_lista(e, z: float) -> str:
    """O lote da peça da lista em que está a cota z, pelo centro e pelo comprimento dela."""
    return min(li.pecas(e), key=lambda x: abs(x.centro[2] - z) - x.comprimento / 2000).lote


def test_solidos_prontos_nao_se_montam_de_novo(dividida, monkeypatch):
    from estructo.geometria import solidos_metalicos as sm
    _p, e, _h, viga = dividida
    cena = Cena3D()
    cena.carregar(e)
    esperada = ca.pintura(e, ca.LOTE)
    monkeypatch.setattr(sm, "das_vigas", lambda *_a: pytest.fail("montou de novo"))
    assert ca.pintura(e, ca.LOTE, cena.por_elemento) == esperada and ca.pintura(e, ca.LOTE, e3.Estrutura(solidos=cena.por_elemento).solidos) == esperada


# --- a cena -------------------------------------------------------------------------------------------------------------
def test_cena_pinta_e_apaga_por_vao(dividida):
    _p, e, _h, viga = dividida
    cena = Cena3D()
    cena.carregar(e)
    p = ca.pintura(e, ca.LOTE)
    assert [s.id for s in cena.por_elemento[viga]] == [t.solido for t in p.trechos[viga]] and {t.solido for t in p.trechos[viga]} <= set(cena.exibidos)
    a, b = (t.solido for t in p.trechos[viga])
    cena.definir_mapa({a: (1.0, 0.0, 0.0), b: (0.0, 1.0, 0.0)})
    assert viga not in cena.apagados() and not {a, b} & cena.apagados()
    cena.definir_mapa({a: (1.0, 0.0, 0.0)})                                # o lote do segundo vão desligado na legenda
    assert b in cena.apagados() and not {a, viga} & cena.apagados()


def test_pecas_exatas_por_vao(dividida):
    """Com as chapas e os parafusos ligados, cada vão continua com a cor dele, do perfil aos parafusos."""
    from estructo.aplicacoes import metalica_3d as m3
    from estructo.aplicacoes import metalica_desenho as md
    from estructo.geometria.solidos import solidos_do_edificio
    p, e, _h, viga = dividida
    d = m3.montar(md.montar(e, p.criterios), solidos_do_edificio(e))
    trechos = {t.solido: t for t in ca.pintura(e, ca.LOTE).trechos[viga]}
    da_viga = [s for s in d.solidos if s.elemento_id == viga]
    assert viga in d.trocados and {s.trecho for s in da_viga} == set(trechos)
    perfis = [s for s in da_viga if s.id.endswith(":perfil")]
    assert len(perfis) == 2 and len({s.id for s in d.solidos}) == len(d.solidos)
    for s in perfis:
        assert abs((s.caixa[0] + s.caixa[3]) / 2 - _meio_x(trechos[s.trecho])) < 0.05
    prismas = solidos_do_edificio(e)
    lances = {i: {p.id for p in ps} for i, ps in prismas.items() if ps and ps[0].tipo == "Pilar"}
    dos_pilares = [s for s in d.solidos if s.elemento_id in lances]
    assert dos_pilares and all(s.trecho in lances[s.elemento_id] if len(lances[s.elemento_id]) > 1 else not s.trecho for s in dos_pilares)


def test_chapa_na_cor_do_vao(dividida):
    """No mapa por lote a chapa tem a cor da peça em que é soldada; o parafuso e o grout ficam com a deles, e a do layer volta ao desligar."""
    from estructo.geometria.pecas_de_aco import TIPO_CHAPA, TIPO_PARAFUSOS
    from estructo.aplicacoes.metalica_3d import PecaExata
    from estructo_ui.vista3d.renderer_vtk import RendererVTK
    r = RendererVTK()
    t = ((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0))
    def peca(nome, tipo):
        return PecaExata(f"v:p:1:2:{nome}", "v", tipo, "p", 1, t[0:1], (), 0.0, 1.0, vertices=t, triangulos=((0, 1, 2),), cor_propria=(1.0, 0.5, 0.0), trecho="v:p:1:2")
    chapa, parafuso, grout = peca("chapas", TIPO_CHAPA), peca("parafusos", TIPO_PARAFUSOS), peca("grout", TIPO_CHAPA)
    r.definir_cores({"v:p:1:2": (0.0, 0.0, 1.0)})
    assert r._cor_propria(chapa) == (1.0, 0.5, 0.0)                         # noqa: SLF001  (aproveitamento: como antes)
    r.definir_no_mapa(True, chapas=True)
    assert r._cor_propria(chapa) is None                                    # noqa: SLF001
    assert r._cor_propria(parafuso) == r._cor_propria(grout) == (1.0, 0.5, 0.0)     # noqa: SLF001
    r.definir_no_mapa(False)
    assert r._cor_propria(chapa) == (1.0, 0.5, 0.0)                         # noqa: SLF001


# --- a vista de trabalho ------------------------------------------------------------------------------------------------
def test_repartir_a_peca(dividida):
    """Com a viga lançada numa reta só, o eixo troca de cor no pilar do meio, em x = 6 m, e cada linha do corpo fica com o vão em que está."""
    _p, e, _h, viga = dividida
    v = next(v for pav in e.pavimentos for v in pav.vigas if v.id == viga)
    v.pontos = [v.pontos[0], v.pontos[-1]]
    x = next(x for x in e3.estrutura(e).pecas if x.peca.id == viga)
    corpo = np.asarray(x.arestas, float).reshape(-1, 6)
    trechos = ca.pintura(e, ca.LOTE).trechos[viga]
    a, b = e3.repartir(x.peca, corpo, tuple((t.caixa, t.valor) for t in trechos))
    assert (a[0], b[0]) == ("Lote 1", "Lote 2")
    assert a[2][0, [0, 3]] == pytest.approx([0.0, 6.0]) and b[2][0, [0, 3]] == pytest.approx([6.0, 12.0])
    assert len(a[1]) + len(b[1]) == len(corpo) and a[1][:, [0, 3]].max() < 6.0 < b[1][:, [0, 3]].min()
    [(marca, linhas, eixo)] = e3.repartir(x.peca, None, (((0.0, 50.0, 0.0, 1.0, 51.0, 0.3), "longe"),))
    assert marca == "longe" and linhas is None and eixo[0, 3] == 12.0


def test_trecho_curto_da_barra_quebrada():
    """Viga (0;0)-(2;0)-(12;0) com apoio em x = 6 m: o pedaço de 0 a 2 m é do primeiro vão e o de 2 a 12 m troca de cor em 6 m."""
    from types import SimpleNamespace
    partes = (((0.0, -0.1, 6.7, 6.0, 0.1, 7.0), "um"), ((6.0, -0.1, 6.7, 12.0, 0.1, 7.0), "dois"))
    [(marca, _l, eixo)] = e3.repartir(SimpleNamespace(a=(0.0, 0.0, 7.0), b=(2.0, 0.0, 7.0)), None, partes)
    assert marca == "um" and eixo[0].tolist() == [0.0, 0.0, 7.0, 2.0, 0.0, 7.0]
    a, b = e3.repartir(SimpleNamespace(a=(2.0, 0.0, 7.0), b=(12.0, 0.0, 7.0)), None, partes)
    assert (a[0], b[0]) == ("um", "dois") and a[2][0, 3] == pytest.approx(6.0) == b[2][0, 0]
    a, b = e3.repartir(SimpleNamespace(a=(5.0, 0.0, 7.0), b=(12.0, 0.0, 7.0)), None, partes)
    assert (a[0], b[0]) == ("um", "dois") and a[2][0, 3] == pytest.approx(6.0)


# --- as telas -----------------------------------------------------------------------------------------------------------
@pytest.fixture
def janela(dividida, qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    p, _e, _h, viga = dividida
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.resize(1500, 900)
    j.show()
    j.definir_projeto(p)
    j.selecionar_na_arvore(j.nos["Edifícios"].child(0).data())
    return j, j.projeto.edificios[0], viga


def test_mapa_do_edificio(janela):
    j, e, viga = janela
    j.colorir_por(ca.LOTE)
    vista = j.vista_principal.vista3d
    a, b = (t.solido for t in ca.pintura(e, ca.LOTE).trechos[viga])
    assert vista.cena.mapa_cores[a] == _cor(ca.CORES[0]) and vista.cena.mapa_cores[b] == _cor(ca.CORES[1])
    assert ca.VARIOS not in vista.legenda_mapa.linhas and vista.legenda_mapa.linhas["=Lote 1"][2].text() == "1"
    vista.legenda_mapa.linhas["=Lote 2"][1].click()
    assert b not in vista.cena.mapa_cores and b in vista.cena.apagados()


def test_planta_com_a_viga_em_duas_cores(janela):
    from PySide6.QtCore import Qt
    j, e, viga = janela
    j.definir_arranjo("Só planta")
    alto = max(e.pavimentos, key=lambda x: x.cota)
    from estructo_ui.navegador import alvo_do_item
    j.abrir_editor(alvo_do_item(("pavimento", e.id, alto.id), j._rotulos))  # noqa: SLF001
    planta = j.abas_centrais.currentWidget().plantas["Planta"]
    j.colorir_por(ca.LOTE)
    item = next(i for i in planta.itens[viga] if i.brush().style() != Qt.BrushStyle.NoBrush)
    g = item.brush().gradient()
    assert item.brush().style() == Qt.BrushStyle.LinearGradientPattern
    assert (g.start().x(), g.finalStop().x()) == pytest.approx((3.0, 9.0), abs=0.01)
    paradas = g.stops()
    assert paradas[1][0] == pytest.approx(0.5, abs=0.01) and paradas[0][1] == paradas[1][1] != paradas[2][1] == paradas[3][1]


def test_vista_de_trabalho(janela):
    j, _e, viga = janela
    t = j.abrir_nos_e_barras()
    t.colorir_por(ca.LOTE)
    assert [cor for _c, cor in t.quadro_3d.partes[viga]] == [ca.CORES[0], ca.CORES[1]]
    t.quadro_3d.grab()
    t.colorir_por("")
    assert not t.quadro_3d.partes
    t.close()
