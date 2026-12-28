"""AS.2n: a marca de fábrica da peça de aço escolhida, no painel Propriedades e no 3D.

Contas à mão com o galpão da MET.20c: 6 pilares e 4 vigas de dois vãos de 6 m, ou 8 peças de viga, uma por vão.
"""
from __future__ import annotations

from collections import Counter

import pytest
from test_listas_lotes_aco_as8 import galpao  # noqa: F401
from test_macros_de_ligacao_met28 import g  # noqa: F401
from test_macros_de_ligacao_met28c import tesoura  # noqa: F401
from test_pecas_soldadas_met25 import _chapa, obra  # noqa: F401

from estructo.aco import fabricacao as fb
from estructo.aplicacoes import marca_da_peca as mp
from estructo.aplicacoes import numerar_pecas as np_
from estructo.modelo import comandos as cm


# --- a marca de cada elemento -------------------------------------------------------------------------------------------
def test_a_marca_e_a_da_fabricacao(galpao):  # noqa: F811
    _p, e, _h = galpao
    f, lidas = fb.fabricacao(e), mp.ler(e)
    for m in f.marcas:
        for x in m.pecas:
            assert m.marca in {p.marca for p in lidas.por_id[x.elemento_id]}
    assert sum(len({id(p) for p in ps}) for ps in lidas.por_id.values()) == 6 + 8
    pilar = e.pilares[0].id
    x = lidas.das([pilar])
    [m] = [m for m in f.marcas if pilar in m.elementos]
    assert x.titulo == m.marca and x.marcas == ((m.marca, 1),) and not x.a_rever
    assert x.detalhe.startswith(f"{m.quantidade} iguais na obra" if m.quantidade > 1 else "única na obra") and x.detalhe.endswith("provisória")
    assert x.pecas[0].peso == pytest.approx(m.peca.peso)


def test_viga_de_dois_vaos_e_varias_pecas(galpao):  # noqa: F811
    _p, e, _h = galpao
    lidas, v = mp.ler(e), e.pavimentos[2].vigas[0]
    x = lidas.das([v.id])
    assert len(x.pecas) == 2 and sum(n for _m, n in x.marcas) == 2 and x.detalhe.startswith("2 peças, uma por trecho · ")
    assert len({p.centro for p in x.pecas}) == 2                                                   # uma marca no 3D em cada vão
    todas = lidas.das([p.id for p in e.pilares])
    assert sum(n for _m, n in todas.marcas) == 6 and todas.detalhe.startswith("6 peças · ")
    iguais = lidas.iguais_a([p for p in todas.pecas if p.marca == todas.marcas[0][0]])
    assert len(iguais) == todas.marcas[0][1] and iguais <= {p.id for p in e.pilares}
    assert lidas.das(["não existe"]) == mp.Escolha(detalhe=mp.SEM_DETALHE) and lidas.das(["não existe"]).titulo == "sem marca"


def test_titulo_com_muitas_marcas():
    def escolha(*marcas):
        return mp.Escolha(marcas, pecas=(None,) * sum(n for _m, n in marcas))
    assert escolha(("VG1", 1)).titulo == "VG1" and escolha(("VG1", 2)).titulo == "VG1 (2)"
    assert escolha(("VG1", 1), ("VG2", 1)).titulo == "VG1, VG2" and escolha(("VG1", 1), ("VG2", 2)).titulo == "VG1, VG2 (2)"
    assert escolha(*((f"VG{k}", 1) for k in range(1, 7))).titulo == "VG1, VG2, VG3, VG4 e mais 2"


def test_chapa_soldada_e_tesoura(obra, tesoura):  # noqa: F811
    from estructo.aplicacoes import lancar_pecas as lp
    _p, e, _h, _v = obra
    c = _chapa(obra, (-0.1, 1.0), (0.1, 1.3), espessura=12.5, onde=lp.FACE_DA_FRENTE)
    f, lidas = fb.fabricacao(e), mp.ler(e)
    [peca] = lidas.por_id[c.id]
    dono = next(i for i in peca.ids if i != c.id)
    assert lidas.das([c.id]).titulo == lidas.das([dono]).titulo                                    # vai soldada no pilar
    da_chapa = f.chapas[f.formas_do_modelo[c.id]]
    assert lidas.das([c.id]).detalhe.startswith(f"chapa {da_chapa} · conjunto de ") and da_chapa not in lidas.das([dono]).detalhe
    lidas = mp.ler(tesoura.e)
    [t] = {id(p): p for ps in lidas.por_id.values() for p in ps if len(p.perfis) > 5}.values()
    assert {lidas.das([i]).titulo for i in t.ids if i in lidas.por_id} == {t.marca}


def test_situacao_depois_de_numerar(galpao):  # noqa: F811
    _p, e, h = galpao
    h.executar(np_.numerar(e))
    pilar = e.pilares[0].id
    antes = mp.ler(e).das([pilar])
    assert antes.detalhe.endswith("numerada") and not antes.a_rever
    for p in e.pilares:                                                      # todos mudam: a marca fica com eles
        h.executar(cm.alterar(e, p.id, lances=[type(x)(**{**vars(x), "perfil": "W 310 × 38,7"}) for x in p.lances]))
    depois = mp.ler(e).das([pilar])
    assert depois.a_rever and depois.detalhe.endswith("mudou depois de numerada") and depois.titulo == antes.titulo
    assert mp.ler(e).das([p.id for p in e.pilares]).detalhe.endswith("há marca a rever")


def test_barras_da_mesma_peca_do_ifc(tmp_path):
    """A viga curva do arquivo vira várias barras (AS.2i): todas têm a marca da peça."""
    import math

    from test_barras_do_ifc_as2i import _curva, _ler, _pilares
    from test_ifc_advance_as2e import _Advance
    raio, giro, a = 10000.0, math.radians(60), _Advance()
    _pilares(a, *((raio * math.cos(t), raio * math.sin(t)) for t in (0.0, giro)))
    _curva(a, raio, giro, 110.0)
    e, _avisos = _ler(a, tmp_path)
    lugares = [(p.marca, x) for d in e.detalhamentos_metalicos for p in d.pecas for x in p.lugares if x.outros]
    assert lugares
    lidas = mp.ler(e)
    for marca, x in lugares:
        assert {lidas.das([i]).titulo for i in x.elementos} == {marca} and lidas.das([x.outros[0]]).detalhe.endswith("do arquivo IFC")
        assert len(lidas.das(x.elementos).pecas) == 1


def test_chapa_solta_com_a_marca_de_um_conjunto():
    """O arquivo do fabricante pode dar à chapa solta a marca de um conjunto: uma não conta nem escolhe a outra."""
    from estructo.aco import numeracao as nu
    from estructo.aplicacoes.listas_aco import Peca
    from estructo.modelo import pecas_soldadas as ps

    def peca(funcao, *ids):
        return Peca("", "P1", funcao, "P1", "", "", 0.0, 10.0, (0.0, 0.0, 0.0), ids=ids)
    a, b, solta = peca("pilar", "a"), peca("pilar", "b"), peca(ps.CHAPA, "c")
    lidas = mp.MarcasDaObra({"a": (a,), "b": (b,), "c": (solta,)}, iguais=Counter({("P1", False): 2, ("P1", True): 1}),
                            situacao={("P1", False): mp.SITUACAO[nu.FIXA], ("P1", True): mp.DO_ARQUIVO})
    assert lidas.das(["a"]).detalhe == "2 iguais na obra · 10,0 kg · numerada" and lidas.das(["c"]).detalhe == "única na obra · 10,0 kg · do arquivo IFC"
    assert lidas.iguais_a([a]) == {"a", "b"} and lidas.iguais_a([solta]) == {"c"}


# --- na janela ----------------------------------------------------------------------------------------------------------
@pytest.fixture
def janela(galpao, qtbot):  # noqa: F811
    from estructo_ui.janela_principal import JanelaPrincipal
    p, _e, _h = galpao
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.resize(1500, 900)
    j.show()
    j.definir_projeto(p)
    j.selecionar_na_arvore(j.nos["Edifícios"].child(0).data())
    return j, j.projeto.edificios[0]


def _lida(qtbot, j) -> None:
    qtbot.waitUntil(lambda: j.marcas._em_dia() and not j.inspector.marca.isHidden(), timeout=20000)  # noqa: SLF001


def test_faixa_e_marca_no_3d(janela, qtbot):
    j, e = janela
    faixa, vista = j.inspector.marca, j.vista_principal.vista3d
    assert faixa.isHidden() and j.marcas._conta is None  # noqa: SLF001
    pilar, viga = e.pilares[0].id, e.pavimentos[2].vigas[0].id
    esperado = mp.ler(e)
    j._selecionar_do_3d({pilar})  # noqa: SLF001
    assert faixa.marca.text() == "lendo…"
    _lida(qtbot, j)
    assert faixa.marca.text() == esperado.das([pilar]).titulo and faixa.detalhe.text() == esperado.das([pilar]).detalhe
    assert [r.texto for r in vista._rotulos_das_marcas] == [faixa.marca.text()]  # noqa: SLF001
    j._selecionar_do_3d({viga})  # noqa: SLF001
    assert faixa.marca.text() == esperado.das([viga]).titulo and len(vista._rotulos_das_marcas) == 2          # na hora, sem ler de novo  # noqa: SLF001
    vista.desenhar()
    assert vista._marcas_no_3d[1].n_rotulos == 2  # noqa: SLF001
    vista.cena.ocultar({viga})
    vista.desenhar()
    assert vista._marcas_no_3d is None  # noqa: SLF001
    vista.cena.mostrar_tudo()
    vista.acoes_exatas["marca"].trigger()                                    # desligada no 3D, a do painel fica
    assert not vista._rotulos_das_marcas and faixa.marca.text() == esperado.das([viga]).titulo and not vista.acoes_exatas["marca"].isChecked()  # noqa: SLF001
    vista.acoes_exatas["marca"].trigger()
    assert len(vista._rotulos_das_marcas) == 2  # noqa: SLF001
    j._selecionar_do_3d(())  # noqa: SLF001
    assert faixa.isHidden() and not vista._rotulos_das_marcas  # noqa: SLF001


def test_a_marca_acompanha_o_modelo(janela, qtbot):
    j, e = janela
    pilar = e.pilares[0].id
    j._selecionar_do_3d({pilar})  # noqa: SLF001
    _lida(qtbot, j)
    assert j.inspector.marca.detalhe.text().endswith("provisória")
    assert j._executar_dominio(np_.numerar(e, j.projeto.criterios))  # noqa: SLF001
    qtbot.waitUntil(lambda: j.inspector.marca.detalhe.text().endswith("numerada"), timeout=20000)
    j.desfazer_modelo()
    qtbot.waitUntil(lambda: j.inspector.marca.detalhe.text().endswith("provisória"), timeout=20000)


def test_escolher_iguais_e_abrir_a_lista(janela, qtbot):
    j, e = janela
    j._selecionar_do_3d({e.pilares[0].id})  # noqa: SLF001
    _lida(qtbot, j)
    marca = j.inspector.marca.marca.text()
    todos = {i for m in fb.fabricacao(e, j.projeto.criterios).marcas if m.marca == marca for i in m.elementos}
    assert len(todos) > 1
    j.inspector.marca.botao_iguais.click()
    assert j._selecao_3d == todos and j.inspector.marca.marca.text() == f"{marca} ({len(todos)})"  # noqa: SLF001
    abertas = []
    j.abrir_pecas_e_conjuntos = lambda *a: abertas.append(a)
    j.inspector.marca.botao_numerar.click()
    assert abertas == [(True, e)]


def test_erro_na_leitura_nao_derruba(janela, qtbot, monkeypatch):
    from estructo_ui import marcas_tela as mt

    def quebra(*_a):
        raise ValueError("modelo no meio de uma edição")
    j, e = janela
    monkeypatch.setattr(mt, "ler", quebra)
    j._selecionar_do_3d({e.pilares[0].id})  # noqa: SLF001
    qtbot.waitUntil(lambda: j.inspector.marca.marca.text() == mt.FALHOU, timeout=20000)
    assert not j.inspector.marca.botao_iguais.isVisible()


def test_vista_de_trabalho_repete_a_marca(janela, qtbot):
    j, e = janela
    v = j.abrir_nos_e_barras()
    v.definir_selecao({e.pilares[0].id})
    v.elementoClicado.emit(e.pilares[0].id, False)
    _lida(qtbot, j)
    qtbot.waitUntil(lambda: v.propriedades.marca.marca.text() == j.inspector.marca.marca.text(), timeout=5000)
    v.close()


def test_muitas_pecas_ficam_sem_marca_no_3d(janela, qtbot, monkeypatch):
    from estructo_ui import marcas_tela as mt
    j, e = janela
    monkeypatch.setattr(mt, "NO_3D", 5)
    j._selecionar_do_3d({p.id for p in e.pilares})  # noqa: SLF001
    _lida(qtbot, j)
    assert not j.vista_principal.vista3d._rotulos_das_marcas  # noqa: SLF001
    assert Counter(p.marca for p in j.marcas.escolha.pecas) == Counter(dict(j.marcas.escolha.marcas))


def _folha(j, e):
    from estructo.modelo.emissao import Folha
    e.folhas.append(Folha("F1", "Folha", "A1"))
    j.abrir_folha(e.id, e.folhas[0].id)


def _escolher_e_abrir_a_folha(j, e, qtbot, durante_a_leitura: bool) -> None:
    j._selecionar_do_3d({e.pilares[0].id})  # noqa: SLF001
    if not durante_a_leitura:
        _lida(qtbot, j)
    _folha(j, e)


@pytest.mark.parametrize("durante_a_leitura", [True, False])
def test_com_a_folha_na_frente_a_faixa_nao_entra_no_painel_dela(janela, qtbot, durante_a_leitura):
    j, e = janela
    faixa = j.inspector.marca
    _escolher_e_abrir_a_folha(j, e, qtbot, durante_a_leitura)
    qtbot.waitUntil(j.marcas._em_dia, timeout=20000)  # noqa: SLF001
    assert faixa.isHidden() and j.inspector.painel_externo is not None
    j.pecas_exatas.modelo_mudou()
    assert faixa.isHidden()
    qtbot.waitUntil(j.marcas._em_dia, timeout=20000)  # noqa: SLF001
    assert faixa.isHidden()
    j.abas_centrais.setCurrentIndex(0)                                       # de volta ao modelo, com a peça ainda escolhida
    assert j._selecao_3d == {e.pilares[0].id} and not faixa.isHidden() and j.inspector.painel_externo is None  # noqa: SLF001
    assert faixa.marca.text() == mp.ler(e).das([e.pilares[0].id]).titulo


def test_o_3d_noutra_janela_segue_a_escolha_com_a_folha_na_frente(janela, qtbot):
    j, e = janela
    viga = e.pavimentos[2].vigas[0].id
    w = j.abrir_vista3d_em_janela(e)
    _escolher_e_abrir_a_folha(j, e, qtbot, False)
    j._ao_clicar_no_3d(viga, False)  # noqa: SLF001
    assert j._selecao_3d == {viga}  # noqa: SLF001
    certas = sorted(p.marca for p in mp.ler(e).das([viga]).pecas)
    assert sorted(r.texto for r in w.vista._rotulos_das_marcas) == certas and j.inspector.marca.isHidden()  # noqa: SLF001
    j._ao_clicar_no_3d("", False)  # noqa: SLF001
    assert not w.vista._rotulos_das_marcas  # noqa: SLF001


def test_o_3d_aberto_depois_ja_nasce_com_a_marca(janela, qtbot):
    j, e = janela
    j._selecionar_do_3d({e.pilares[0].id})  # noqa: SLF001
    _lida(qtbot, j)
    w = j.abrir_vista3d_em_janela(e)
    assert [r.texto for r in w.vista._rotulos_das_marcas] == [j.inspector.marca.marca.text()]  # noqa: SLF001


def test_perfil_da_biblioteca_alterado_pede_nova_leitura(janela, monkeypatch):
    from estructo_ui.janelas import central_perfis
    from estructo_ui.principal import perfis_e_materiais as pm

    class Central:
        mudou = True

        def __init__(self, *_a): ...
        def exec(self): ...
        def deleteLater(self): ...
    j, _e = janela
    monkeypatch.setattr(central_perfis, "CentralDePerfis", Central)
    antes = j.pecas_exatas.versao
    pm.abrir_central(j)
    assert j.pecas_exatas.versao == antes + 1


def test_numerar_abre_o_edificio_da_peca(janela):
    from estructo.modelo import duplicar_edificio
    j, _e = janela
    outro = duplicar_edificio(j.projeto, j.projeto.edificios[0], "B")
    outro = outro if hasattr(outro, "pilares") else j.projeto.edificios[-1]
    assert j._edificio_de_trabalho() is not outro  # noqa: SLF001
    aberta = j.abrir_pecas_e_conjuntos(True, outro)
    assert aberta.edificio is outro
    aberta.close()
