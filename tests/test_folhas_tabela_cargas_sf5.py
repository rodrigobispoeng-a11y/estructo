"""SF.5 e SF.6 (23/12/2026): a tabela geral de cargas acompanha as reações do global; o eixo, o terreno e o corte do
edifício noutra folha marcam as folhas que os mostram; a emissão avisa o desenho que não deu para refazer.

Oráculo: as reações escritas à mão nas linhas da tabela (o pórtico é trocado por elas) e as listas de folhas marcadas
escritas à mão sobre o modelo de `tests.test_elementos_fisicos._modelo`.
"""
from types import SimpleNamespace as NS

import pytest

from estructo import execucao_global as eg
from estructo.desenho import documento as dd
from estructo.desenho import planta_cargas_desenho as pcd
from estructo.desenho import planta_folha as plf
from estructo.desenho import tabela_cargas_folha as tcf
from estructo.fundacoes import planta_cargas as pc
from estructo.modelo import comandos as cmd
from estructo.modelo import elementos as el
from estructo.modelo import emissao as em
from estructo.modelo import invalidacao as inv
from estructo.modelo.emissao import VistaFolha
from estructo_ui.principal.referencias import ReferenciasExternasMixin
from tests.test_folhas_cortes_sf3 import _janela, _marcadas, ctx  # noqa: F401 (fixture)

CASOS = [pc.CasoPlanta(1, "Todas", "TODAS", "caso")]


@pytest.fixture
def tabela(ctx, monkeypatch):  # noqa: F811
    """A tabela na folha do Térreo com Fz(P1) = 20,40 tf, e o pórtico «guardado» com as reações de `fz`."""
    c = ctx
    fz = {"P1": 20.40}
    c.e.planta_cargas = {"selecao": {"TODAS": ["FZ"]}}

    def processar(_projeto, _e, portico, opcoes):
        assert portico is c.portico
        return CASOS, ["TODAS"], [pc.LinhaPlanta(k, k, {"TODAS": (0, 0, v, 0, 0, 0)}) for k, v in fz.items()], []
    c.portico, c.fz = NS(com_extras=True), fz
    monkeypatch.setattr(pc, "processar", processar)
    monkeypatch.setattr(eg, "portico_guardado", lambda *a: c.portico)
    _casos, esc, linhas, _av = pc.processar(None, None, c.portico, None)
    c.tab = pcd.documento(c.e, c.terreo.id, CASOS, esc, linhas, pc.opcoes_do_edificio(c.e))
    c.tab.aplicacao["reacoes"] = tcf.marca(c.projeto, c.e)
    c.e.documentos.append(c.tab)
    c.vista = VistaFolha(c.f.terreo.id, c.tab.id, 50, posicao=(300.0, 400.0))
    c.e.vistas_folha.append(c.vista)
    return c


def _engrossar(c):
    """Uma viga do Tipo muda: a fôrma do Térreo não, as reações sim."""
    c.h.executar(cmd.alterar(c.e, c.tipo.vigas[0].id, h=0.60))
    for f in c.e.folhas:
        em.marcar_em_dia(f)


def _textos(c):
    doc = next(d for d in c.e.documentos if d.tipo == plf.TIPO_PLANTA_CARGAS)
    return [t.dxf.text for t in plf.dxf_do_documento(doc).modelspace().query("TEXT")]


def _refazer(c):
    j = _janela(c)
    j.planta_para_folha = lambda *a, **k: (_ for _ in ()).throw(ValueError("fora do teste"))
    n = ReferenciasExternasMixin.refazer_plantas_das_folhas(j, c.e, [c.f.terreo.id])
    return n, j._folhas_nao_refeitas.get(c.f.terreo.id, [])


def test_global_marca_a_folha_so_quando_a_reacao_muda(tabela):
    c = tabela
    assert tcf.conferir(c.projeto, c.e) == []                    # o mesmo modelo
    _engrossar(c)
    assert tcf.conferir(c.projeto, c.e) == []                    # outro modelo, as mesmas reações
    c.fz["P1"] = 21.10
    em.emitir(c.f.terreo, "23/12/2026")
    assert tcf.conferir(c.projeto, c.e) == ["Formas — Térreo"] == _marcadas(c.e)
    assert c.f.terreo.status == em.ATUALIZAR
    assert em.descricao_desatualizada(c.f.terreo) == "Alterado detalhamento das reações na tabela geral de cargas"


def test_sem_portico_guardado_vale_a_marca_do_modelo(tabela):
    c = tabela
    c.portico = None
    assert tcf.conferir(c.projeto, c.e) == []
    _engrossar(c)
    assert tcf.conferir(c.projeto, c.e) == ["Formas — Térreo"]


def test_atualizar_refaz_a_tabela_no_lugar(tabela):
    c = tabela
    _engrossar(c)
    c.fz["P1"] = 21.10
    assert "20.40" in _textos(c)
    assert _refazer(c)[0] == 1
    assert "21.10" in _textos(c) and "20.40" not in _textos(c)
    v = next(x for x in c.e.vistas_folha if x.id == c.vista.id)
    assert (v.documento_id, v.posicao) == (c.tab.id, (300.0, 400.0))     # o mesmo desenho, no mesmo lugar
    assert _refazer(c)[0] == 0                                           # já em dia
    inv.marcar_refeitas(c.projeto, c.e, {c.f.terreo.id})
    assert "Formas — Térreo" not in _marcadas(c.e)
    c.h.desfazer()
    assert "20.40" in _textos(c) and "Formas — Térreo" in _marcadas(c.e)       # as cargas antigas voltam com a marca


def test_tabela_com_mais_linhas_mantem_o_canto_superior_direito(tabela):
    """Uma linha a mais (4 mm no papel): o topo e a direita ficam, a base desce 4 mm."""
    c = tabela

    def cantos():
        doc = next(d for d in c.e.documentos if d.tipo == plf.TIPO_PLANTA_CARGAS)
        v = next(x for x in c.e.vistas_folha if x.documento_id == doc.id)
        cx = dd.caixa(doc)
        return [v.posicao[0] + (cx[2] - v.origem[0]) * 1000 / v.escala,
                v.posicao[1] + (cx[3] - v.origem[1]) * 1000 / v.escala,
                v.posicao[1] + (cx[1] - v.origem[1]) * 1000 / v.escala]
    c.projeto.criterios_pranchas.tipicos_tabela_cargas = []
    # a vista como a folha a põe (a posição é a do canto inferior esquerdo)
    cx = dd.caixa(c.tab)
    c.vista.origem = (cx[0], cx[1])
    antes = cantos()
    _engrossar(c)
    c.fz["P2"] = 15.0
    assert _refazer(c)[0] == 1
    depois = cantos()
    assert depois[:2] == pytest.approx(antes[:2], abs=0.05)
    assert antes[2] - depois[2] == pytest.approx(4.0, abs=0.05)


@pytest.mark.parametrize("portico", [None, NS(com_extras=False)])
def test_sem_o_portico_de_agora_a_tabela_espera_o_global(tabela, portico, monkeypatch):
    c = tabela
    _engrossar(c)
    c.portico = portico
    monkeypatch.setattr(eg, "portico_completo", lambda *a: pytest.fail("não resolve o pórtico"))
    n, falhas = _refazer(c)
    assert n == 0 and any(tcf.ESPERA_O_GLOBAL in t for t in falhas)
    assert "20.40" in _textos(c)


def test_eixo_marca_as_plantas_e_a_locacao_geral(ctx):  # noqa: F811
    c = ctx
    em.emitir(c.f.tipo, "23/12/2026")
    c.h.executar(cmd.criar(c.e, el.Eixo("A", pontos=[(0.0, 0.0), (0.0, 5.0)])))
    assert _marcadas(c.e) == ["Formas — Tipo", "Formas — Térreo"]
    assert c.f.tipo.status == em.ATUALIZAR


def _com_locacao_geral(c):
    doc = dd.DocumentoDesenho(plf.TIPO_LOCACAO_GERAL, "Locação geral", pavimento_id=c.terreo.id,
                              aplicacao={"tipo": plf.APLICACAO, "dxf": "", "objetos": []})
    c.e.documentos.append(doc)
    c.e.vistas_folha.append(VistaFolha(c.f.terreo.id, doc.id, 200))


def test_terreno_ligado_noutro_pavimento_marca_a_locacao_geral(ctx):  # noqa: F811
    c = ctx
    _com_locacao_geral(c)
    ref = el.DesenhoPlanta(tipo="Detalhe", pontos=[(0.0, 0.0)],
                           conteudo={"tamanho_real": True, "referencia": {"terreno": [[0, 0], [10, 0], [10, 20]]}})
    from estructo.desenho import referencia_externa as rx
    assert rx.e_referencia(ref)
    dif = cmd.Diferenca("ref", c.e.id, criados=(cmd.Entrada(ref.id, "DesenhoPlanta", c.tipo.id, 0, ref),))
    assert inv._marcar_eixos_e_terreno(c.e, dif) == []              # nenhuma emitida
    assert _marcadas(c.e) == ["Formas — Térreo"]


def test_corte_do_edificio_noutra_folha_marca_com_solido(ctx):  # noqa: F811
    """O corte A na folha do Térreo: a viga do Tipo marca a folha; o texto do Tipo não."""
    c = ctx
    c.e.vistas_folha[0].folha_id = c.f.terreo.id
    c.h.executar(cmd.criar(c.e, el.DesenhoPlanta(tipo="Texto", pontos=[(1.0, 1.0)], texto="obs"), c.tipo.id))
    assert _marcadas(c.e) == ["Formas — Tipo"]
    c.h.executar(cmd.alterar(c.e, c.tipo.vigas[0].id, h=0.60))
    assert "Formas — Térreo" in _marcadas(c.e)


def test_processo_da_emissao_devolve_o_que_nao_refez(ctx, monkeypatch):  # noqa: F811
    from estructo.desenho import emitir as emt
    c = ctx

    def falha(*_a, **_k):
        raise ValueError("o corte não pega nada")
    monkeypatch.setattr(emt, "_DESENHO_DO_PROCESSO", falha)
    falhas = []
    assert emt._refazer_aqui(c.projeto, c.e, c.f.cortes, [c.doc.id], None, falhas) == []
    assert falhas == [f"{c.doc.nome}: o corte não pega nada"]


def test_emissao_avisa_o_desenho_guardado_e_a_folha_segue_marcada(qtbot, ctx, tmp_path):  # noqa: F811
    from estructo_ui.janela_principal import JanelaPrincipal
    c = ctx
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(c.projeto)
    assert j._editar_corte(c.corte.id, (100.0, 100.0), (110.0, 100.0), 2.0)
    c.e.vistas_folha[0].posicao = (150.0, 150.0)                       # dentro da folha: a emissão não trava
    r = j.emitir_folhas(str(tmp_path), [c.f.cortes.id], ["dxf"], False, "23/12/2026", edificio=c.e)
    assert any(a.startswith("Cortes: saiu com o desenho guardado, não foi possível refazer") for a in r.avisos)
    assert "Cortes" in _marcadas(c.e)


def test_folha_de_armacao_deixa_de_esperar_depois_do_global(ctx):  # noqa: F811
    """V1 e V2 mudam de fôrma. O global calcula os dois detalhes; o da V2 foi editado e ficou ⚠: a folha dela espera."""
    import copy

    from estructo.modelo.emissao import Folha
    c = ctx
    vigas = [v for v in c.tipo.vigas if v.nome in ("V1", "V2")]
    docs, folhas = [], []
    for v in vigas:
        d = dd.DocumentoDesenho("armadura_viga", v.nome, pavimento_id=c.tipo.id,
                                aplicacao={"tipo": "viga", "viga_id": v.id, "objetos": []})
        f = Folha(f"Vigas {v.nome}", "Armação de vigas", pavimento_id=c.tipo.id)
        c.e.documentos.append(d)
        c.e.folhas.append(f)
        c.e.vistas_folha.append(VistaFolha(f.id, d.id))
        docs.append(d)
        folhas.append(f)
    for v in vigas:
        c.h.executar(cmd.alterar(c.e, v.id, h=0.60))
    assert all(f.desatualizada for f in folhas)
    assert inv.marcar_refeitas(c.projeto, c.e, {f.id for f in folhas})[0] == []        # antes do global, esperam
    assert inv.detalhes_refeitos(c.e, []) == []                        # o global só de esforços não detalha
    gerados = copy.deepcopy(docs)
    docs[1].desatualizado = True
    assert inv.detalhes_refeitos(c.e, gerados) == ["Vigas V1"]
    assert [bool(f.desatualizada) for f in folhas] == [False, True]


def test_tabela_maior_fica_na_folha_e_na_escala_do_usuario_e_as_observacoes_descem(tabela):
    """Tabela a 1:75 numa folha «Cargas»; uma linha a mais (4 mm a 1:50) desce 4 · 50/75 = 2,67 mm."""
    from estructo.desenho import gerar_folhas as gf
    from estructo.modelo.emissao import Folha
    c = tabela
    f = Folha("Cargas", "Cargas", pavimento_id=c.terreo.id)
    c.e.folhas.append(f)
    cx = dd.caixa(c.tab)
    c.vista.folha_id, c.vista.escala, c.vista.origem = f.id, 75, (cx[0], cx[1])
    obs = dd.DocumentoDesenho("detalhe_tipico", "OBS", pavimento_id=c.terreo.id,
                              aplicacao={"tipo": gf.TIPO_OBS_TABELA_CARGAS, "tabela": c.tab.id})
    c.e.documentos.append(obs)
    c.e.vistas_folha.append(VistaFolha(f.id, obs.id, 50, posicao=(300.0, 350.0)))
    _engrossar(c)
    c.fz["P2"] = 15.0
    ReferenciasExternasMixin.refazer_plantas_das_folhas(_janela(c), c.e, [f.id])
    v = next(x for x in c.e.vistas_folha if x.documento_id == c.tab.id)
    o = next(x for x in c.e.vistas_folha if x.documento_id == obs.id)
    assert (v.folha_id, v.escala, v.posicao) == (f.id, 75, pytest.approx((300.0, 400.0), abs=0.05))
    assert o.posicao == pytest.approx((300.0, 350.0 - 4.0 * 50 / 75), abs=0.05)
    assert "15.00" in _textos(c)


def test_opcoes_da_tabela_nao_pedem_outro_global(ctx):  # noqa: F811
    """Trocar os casos na janela: a marca é a das opções novas, e o pórtico guardado continua o do modelo."""
    from estructo import memoria_global as mg
    from estructo import processamento as prc
    c = ctx

    def chaves():
        return (eg.chave_do_portico(c.projeto, c.e), prc.assinatura_edificio(c.e), mg.conteudo_do_modelo(c.projeto, c.e))
    antes, op = chaves(), pc.OpcoesPlantaCargas(selecao={"TODAS": ["FZ"]})
    marca = tcf.marca(c.projeto, c.e, op)
    c.e.planta_cargas = op.como_dict()
    assert chaves() == antes and tcf.marca(c.projeto, c.e) == marca
    c.projeto.norma = "NBR 6118:2014"
    assert tcf.marca(c.projeto, c.e) != marca


def test_corte_na_folha_de_armacao_nao_espera_o_global(ctx):  # noqa: F811
    """A folha da V1 leva o corte A; a V2 muda: o global não tira a marca do corte, e atualizar a folha tira."""
    import copy

    from estructo.modelo.emissao import Folha
    c = ctx
    v1, v2 = (next(v for v in c.tipo.vigas if v.nome == n) for n in ("V1", "V2"))
    d = dd.DocumentoDesenho("armadura_viga", "V1", pavimento_id=c.tipo.id,
                            aplicacao={"tipo": "viga", "viga_id": v1.id, "objetos": []})
    f = Folha("Armação V1", "Armação de vigas", pavimento_id=c.tipo.id)
    c.e.documentos.append(d)
    c.e.folhas.append(f)
    c.e.vistas_folha.append(VistaFolha(f.id, d.id))
    c.e.vistas_folha[0].folha_id = f.id
    c.h.executar(cmd.alterar(c.e, v2.id, h=0.60))
    inv.detalhes_refeitos(c.e, [copy.deepcopy(d)])
    assert f.desatualizada == [[em.DETALHAMENTO, plf.TIPO_CORTE_EDIFICIO, ""]]
    assert inv.marcar_refeitas(c.projeto, c.e, {f.id}) == (["Armação V1"], [])


@pytest.mark.parametrize("processos", [1, 2])
def test_emissao_em_processos_leva_a_tabela_que_cresceu(qtbot, tabela, tmp_path, monkeypatch, processos):
    """A folha gravada noutro processo sai com a tabela nova, no lugar novo da vista (o projeto foi antes para ele)."""
    import copy

    import ezdxf

    from estructo.desenho import emitir as emt
    from estructo.modelo.emissao import Folha
    from estructo_ui.janela_principal import JanelaPrincipal
    c = tabela
    plantas = {d.id for d in c.e.documentos if d.tipo == plf.TIPO_PLANTA}
    c.e.vistas_folha = [v for v in c.e.vistas_folha if v.documento_id not in plantas]
    c.e.documentos[:] = [d for d in c.e.documentos if d.id not in plantas]
    cx = dd.caixa(c.tab)
    c.vista.origem = (cx[0], cx[1])
    extras = []
    for i in range(4):
        d = copy.deepcopy(c.doc)
        d.id, d.nome, d.tipo, d.aplicacao = f"x{i}", f"D{i}", "detalhe_tipico", {}
        f = Folha(f"Extra {i}", "Detalhes")
        c.e.documentos.append(d)
        c.e.folhas.append(f)
        c.e.vistas_folha.append(VistaFolha(f.id, d.id, 50, posicao=(100.0, 100.0)))
        extras.append(f.id)
    _engrossar(c)
    c.fz.update({"P1": 21.10, "P2-NOME-COMPRIDO-DE-BLOCO-DE-ESTACAS-DA-DIVISA": 15.0})          # mais uma linha e a coluna Elem mais larga
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(c.projeto)
    monkeypatch.setattr(j, "_processos_da_emissao", lambda: processos)
    monkeypatch.setattr(emt._Paralelo, "pegar", lambda *a: None)
    r = j.emitir_folhas(str(tmp_path), [c.f.terreo.id, *extras], ["dxf"], False, "23/12/2026", edificio=c.e)
    arquivo = next(a for a in r.arquivos if "Extra" not in a)
    doc = ezdxf.readfile(arquivo)
    textos = [t.dxf.text for b in (doc.modelspace(), *doc.blocks) for t in b.query("TEXT")]
    assert {"21.10", "15.00", "TABELA GERAL DE CARGAS"} <= set(textos) and "20.40" not in textos
    v = next(x for x in c.e.vistas_folha if x.id == c.vista.id)
    assert v.posicao[0] < 300.0                                         # alargou para a esquerda
    insercoes = {round(i.dxf.insert.x, 2) for i in doc.modelspace().query("INSERT")}
    assert round(v.posicao[0], 2) in insercoes                          # o processo recebeu a vista no lugar novo
