"""T.7e: as duas opções de armadura do «Gerar detalhamento» na obra importada do TQS.

Oráculo (escrito à mão, independente do código): o edifício de duas plantas de `test_tqs_sapatas` (sapatas S1 e S12, P1
circular Ø40 e P12 19/70), com a armadura do TQS só na S1 (N1 9 ø10 C = 138 e N2 9 ø10 C = 147) e no P1 (6 ø10 e 24
estribos ø5 desenhados como polígono, C = 148 na tabela do TQS: o círculo de 108 e 40 de traspasse, como no Ø25 de 101 de uma obra real). «Só com as armaduras do TQS»: saem a S1 e o P1 com
esses números, a S12 e o P12 ficam de fora e na lista, e nenhuma grelha, pórtico ou dimensionamento roda. «Pelo processamento
do Estructo»: a armadura importada sai dos elementos, fica guardada e volta igual, com o detalhe editado e as vistas.
"""
import copy
import dataclasses

import pytest
from test_faixa_estribos_viga import janela  # noqa: F401 (fixture)
from test_tqs_armadura_pilares import _f
from test_tqs_editor_t7 import N2_DIVERGE, _tabela_real
from test_tqs_tabela_ferros import _sapata_s1

from estructo.aplicacoes import detalhar as dtl
from estructo.aplicacoes import origem_armaduras as oa
from estructo.desenho import relacao_ferros as rf
from estructo.desenho import verificacao as vf
from estructo.modelo import Obra, Projeto, VistaFolha
from estructo.modelo import comandos as cm
from estructo.modelo.emissao import Folha
from estructo.tqs import editor as ed
from estructo.tqs import so_tqs

DECAGONO = [(0.0, 0.0), (3.4, -10.4), (12.2, -16.8), (23.1, -16.8), (31.9, -10.4), (35.3, 0.0), (31.9, 10.4),
            (23.1, 16.8), (12.2, 16.8), (3.4, 10.4)]
P1 = {"origem": "TQS", "arquivo": "0001.DWG", "avisos": [], "cobrimento": 2.5, "niveis": [[0, 0.0], [1, 171.4]],
      "faixas": [[0.0, 171.4, 12.5]], "lances_tqs": [1, 1],
      "ferros": [_f(1, 0, 6, 10.0, 0.0, 300.0), _f(2, 4, 24, 5.0, 85.0, poligono=DECAGONO)],
      "tabela": [["50A", 1, 10.0, 6, 300, 1800], ["60A", 2, 5.0, 24, 148, 3552]]}


@pytest.fixture
def sem_calculo(monkeypatch):
    """Qualquer grelha, pórtico ou dimensionamento derruba o teste."""
    from estructo.analitico import grelha
    from estructo.aplicacoes import pilares_do_modelo as pm
    from estructo.lajes import processamento as lpr
    from estructo.vigas import processamento as vpr

    def nao(*_a, **_k):
        raise AssertionError("calculou na opção das armaduras do TQS")
    for modulo, nome in ((vpr, "resolver_grelha"), (vpr, "processar_pavimento"), (lpr, "processar_pavimento"),
                         (pm, "portico_resolvido"), (pm, "armar_dimensionado"), (grelha, "grelha_do_pavimento")):
        monkeypatch.setattr(modulo, nome, nao, raising=False)


def _obra(tabela=None):
    e = _sapata_s1(tabela or _tabela_real())
    next(p for p in e.pilares if p.nome == "P1").armadura_tqs = copy.deepcopy(P1)
    return Projeto(obra=Obra("x"), edificios=[e]), e


def _doc(e, nome):
    return next(d for d in e.documentos if d.nome.split(" ")[0] == nome)


def _aplicar(e, troca):
    cm.aplicar(e, troca.diferenca)
    return troca


def _na_folha(e, doc):
    f = Folha(titulo="Armadura")
    e.folhas = [f]
    v = VistaFolha(folha_id=f.id, documento_id=doc.id, posicao=(100.0, 100.0), escala=25)
    e.vistas_folha = [v]
    return f, v


def test_so_saem_os_que_tem_armadura_do_tqs(sem_calculo):
    proj, e = _obra()
    antes = copy.deepcopy([s.armadura_tqs for s in e.pavimentos[0].sapatas])
    t = _aplicar(e, oa.trocar(proj, e, oa.TQS))
    assert sorted(d.nome.split(" ")[0] for d in e.documentos) == ["P1", "S1"]
    assert [(p.marca, p.quantidade, round(p.comprimento_cm)) for p in rf.posicoes(_doc(e, "S1"))] == [(1, 9, 138), (2, 9, 147)]
    assert [(p.marca, p.quantidade, round(p.comprimento_cm)) for p in rf.posicoes(_doc(e, "P1"))] == [(1, 6, 300), (2, 24, 148)]
    fora = {(f.tipo, f.nome) for f in t.faltas if f.situacao == so_tqs.FORA}
    assert {("Sapatas", "S12"), ("Pilares", "P12")} <= fora
    assert not {n for _t, n in fora} & {"S1", "P1"}
    assert not [f for f in t.faltas if f.situacao == so_tqs.INCOMPLETO]
    assert [s.armadura_tqs for s in e.pavimentos[0].sapatas] == antes       # a armadura importada não muda
    assert (oa.origem(e), oa.em_uso(e)) == (oa.TQS, oa.TQS)


def test_posicao_que_diverge_da_tabela_sai_como_incompleta(sem_calculo):
    proj, e = _obra(N2_DIVERGE)
    t = oa.trocar(proj, e, oa.TQS)
    (f,) = [f for f in t.faltas if f.situacao == so_tqs.INCOMPLETO]
    assert (f.tipo, f.nome) == ("Sapatas", "S1") and "N2" in f.motivo and "N1" not in f.motivo
    assert oa.linhas_das_faltas(t.faltas)[0][0].startswith("Incompleto · Sapatas")


def test_o_detalhe_do_estructo_sai_e_o_desfazer_volta(sem_calculo):
    """A S12 detalhada pelo Estructo sai (não é do TQS); editada, fica guardada e volta na outra opção."""
    proj, e = _obra()
    docs, _ = dtl.gerar(proj, e, ("sapatas",), None, None, None, {}, {})
    e.documentos = docs
    s2 = _doc(e, "S12")
    s2.verificacao = vf.EDITADA
    ids = [d.id for d in e.documentos]
    h = cm.Historico(proj)
    h.executar(oa.trocar(proj, e, oa.TQS).diferenca)
    assert "S12" not in [d.nome.split(" ")[0] for d in e.documentos]
    assert _doc(e, "S1").id in ids                               # o mesmo detalhe, as vistas ficam
    h.executar(oa.trocar(proj, e, oa.ESTRUCTO).diferenca)
    volta = _doc(e, "S12")
    assert volta.verificacao == vf.EDITADA and dtl.mesmo_desenho(volta, s2)
    h.desfazer()
    h.desfazer()
    assert [d.id for d in e.documentos] == ids and e.armaduras_guardadas == {}


def test_ida_ao_processamento_e_volta_devolve_a_mesma_armadura(sem_calculo):
    proj, e = _obra()
    _aplicar(e, oa.trocar(proj, e, oa.TQS))
    s1 = _doc(e, "S1")
    cm.aplicar(e, ed.levar_ao_editor(e, [s1.id]).diferenca)
    s1 = copy.deepcopy(_doc(e, "S1"))
    _folha, vista = _na_folha(e, s1)
    armaduras = copy.deepcopy({x.id: x.armadura_tqs for _t, x, _p in oa._elementos(e)})
    t = _aplicar(e, oa.trocar(proj, e, oa.ESTRUCTO))
    assert not oa.tem_armadura_em_uso(e) and oa.tem_armadura_do_tqs(e)
    assert (oa.origem(e), t.detalhes) == (oa.ESTRUCTO, 2)
    marcado = _doc(e, "S1")
    assert (marcado.id, marcado.verificacao, marcado.desatualizado, marcado.tqs_editor) == (s1.id, vf.GERADA, True, {})
    assert [v.documento_id for v in e.vistas_folha] == [s1.id]
    # o Detalhar do Estructo refaz o S1 no mesmo documento, com a armadura calculada
    cm.aplicar(e, dtl.detalhar(proj, e, ("sapatas",)).diferenca)
    calculado = _doc(e, "S1")
    assert calculado.id == s1.id and not calculado.aplicacao.get(oa.ANTERIOR) and not calculado.desatualizado
    assert not dtl.mesmo_desenho(calculado, s1)
    _aplicar(e, oa.trocar(proj, e, oa.TQS))
    assert {x.id: x.armadura_tqs for _t, x, _p in oa._elementos(e)} == armaduras
    volta = _doc(e, "S1")
    assert volta.id == s1.id and dtl.mesmo_desenho(volta, s1)
    assert (volta.verificacao, volta.tqs_editor, volta.desatualizado) == (s1.verificacao, s1.tqs_editor, False)
    assert [(v.id, v.documento_id) for v in e.vistas_folha] == [(vista.id, s1.id)]
    assert sorted(d.nome.split(" ")[0] for d in e.documentos) == ["P1", "S1"]


def test_repetir_a_opcao_do_tqs_nao_muda_nada(sem_calculo):
    proj, e = _obra()
    _aplicar(e, oa.trocar(proj, e, oa.TQS))
    assert oa.trocar(proj, e, oa.TQS).diferenca.vazia


def test_sobras_so_dos_tipos_processados_e_fora_de_folha_emitida():
    proj, e = _obra()
    _aplicar(e, oa.trocar(proj, e, oa.TQS))
    _aplicar(e, oa.trocar(proj, e, oa.ESTRUCTO))
    dif, saem, ficam = oa.sobras(e, ("sapatas",))
    assert ([n.split(" ")[0] for n in saem], [n.split(" ")[0] for n in ficam]) == (["S1"], ["P1"])
    folha, _v = _na_folha(e, _doc(e, "S1"))
    folha.revisao = 0
    dif, saem, ficam = oa.sobras(e, ("sapatas", "pilares"))
    assert [n.split(" ")[0] for n in saem] == ["P1"] and [n.split(" ")[0] for n in ficam] == ["S1"]
    cm.aplicar(e, dif)
    assert [d.nome.split(" ")[0] for d in e.documentos] == ["S1"]
    assert oa.em_folha_emitida(e, oa.trocar(proj, e, oa.TQS).diferenca) == [_doc(e, "S1").nome]


def test_a_forma_mudada_depois_da_importacao_fica_de_fora(sem_calculo):
    from estructo.tqs import forma_importada as fi
    proj, e = _obra()
    pav = e.pavimentos[0]
    s1 = next(s for s in pav.sapatas if s.nome == "S1")
    s1.armadura_tqs[fi.CHAVE] = fi.assinatura("sapata", s1, pav, e)
    assert not [f for f in oa.trocar(proj, e, oa.TQS).faltas if f.nome.startswith("S1 ") or f.nome == "S1"]
    s1.altura += 0.10
    (f,) = [f for f in oa.trocar(proj, e, oa.TQS).faltas if f.nome.startswith("S1 ") or f.nome == "S1"]
    assert f.situacao == so_tqs.FORA and "fôrma mudou" in f.motivo


def test_guardadas_na_gravacao_e_na_copia_do_edificio(tmp_path):
    from estructo.modelo import arquivo as arquivo_projeto
    from estructo.modelo import duplicar_edificio
    proj, e = _obra()
    _aplicar(e, oa.trocar(proj, e, oa.TQS))
    _aplicar(e, oa.trocar(proj, e, oa.ESTRUCTO))
    arq = tmp_path / "p.estructo"
    arquivo_projeto.salvar(proj, arq)
    e2 = arquivo_projeto.abrir(arq).edificios[0]
    assert e2.armaduras_guardadas == e.armaduras_guardadas
    copia = duplicar_edificio(proj, e, "Cópia")
    _aplicar(copia, oa.trocar(proj, copia, oa.TQS))
    s1 = next(s for s in copia.pavimentos[0].sapatas if s.nome == "S1")
    assert s1.armadura_tqs["ferros"] and s1.id != next(s for s in e.pavimentos[0].sapatas if s.nome == "S1").id


def test_obra_sem_armadura_do_tqs_nao_tem_opcao(qapp):
    from test_tqs_sapatas import _edificio

    from estructo_ui.janelas.gerar_detalhamento import JanelaGerarDetalhamento
    e, _ = _edificio()
    j = JanelaGerarDetalhamento(e)
    assert j.opcoes_armaduras == {} and j.origem_das_armaduras() == ""


# --- na tela ---------------------------------------------------------------------------------------------------------
@pytest.fixture
def tela(janela, qtbot, monkeypatch):  # noqa: F811
    from estructo_ui.janelas import consultas
    from estructo_ui.janelas import gerar_detalhamento as gd
    proj, _e = _obra()
    janela.definir_projeto(proj)
    escolha = {"opcao": oa.TQS, "listas": [], "vistas": []}

    def exec_(self):
        escolha["vistas"].append(self.origem_das_armaduras())
        self.opcoes_armaduras[escolha["opcao"]].setChecked(True)
        self.marcar({"fundacoes", "pilares", "lajes", "protensao"})
        return 1
    monkeypatch.setattr(gd.JanelaGerarDetalhamento, "exec", exec_)
    monkeypatch.setattr(consultas.JanelaResultadoConsulta, "exec", lambda s: escolha["listas"].append(s.linhas))
    return janela, janela.projeto.edificios[0], escolha


def test_gerar_so_com_as_armaduras_do_tqs(tela, sem_calculo, monkeypatch):
    j, e, escolha = tela
    for nome in ("encomendar_textos_lajes", "otimizar_textos_lajes", "_etapa_protensao", "processar"):
        monkeypatch.setattr(j, nome, lambda *a, **k: pytest.fail("cálculo na opção das armaduras do TQS"))
    assert j.gerar_detalhamento() is not None
    assert escolha["vistas"] == [oa.TQS]                           # a obra importada abre nesta opção
    nas_folhas = {v.documento_id for v in e.vistas_folha}
    assert {_doc(e, "S1").id, _doc(e, "P1").id} <= nas_folhas
    (linhas,) = escolha["listas"]
    assert any("S12" in texto for _r, texto in linhas) and any("P12" in texto for _r, texto in linhas)


def test_processamento_cancelado_deixa_as_armaduras_importadas(tela, monkeypatch):
    j, e, escolha = tela
    j.gerar_detalhamento()
    antes = copy.deepcopy(e)
    escolha["opcao"] = oa.ESTRUCTO

    def processar():
        assert not oa.tem_armadura_em_uso(e)                       # o cálculo não vê a armadura do TQS
        j.global_do_processar = None
        return False
    monkeypatch.setattr(j, "processar", processar)
    assert j.gerar_detalhamento() is None
    assert oa.origem(e) == oa.TQS and oa.tem_armadura_em_uso(e)
    assert [d.id for d in e.documentos] == [d.id for d in antes.documentos]
    assert all(dtl.mesmo_desenho(a, b) for a, b in zip(e.documentos, antes.documentos))


def test_pelo_processamento_do_estructo(tela, monkeypatch):
    j, e, escolha = tela
    j.gerar_detalhamento()
    s1 = _doc(e, "S1").id
    escolha["opcao"] = oa.ESTRUCTO

    def processar():
        from types import SimpleNamespace
        j._executar_dominio(dtl.detalhar(j.projeto, e, ("sapatas",)).diferenca)
        j.global_do_processar = SimpleNamespace(cancelado=False, tipos_detalhados=("sapatas", "pilares"))
        return True
    monkeypatch.setattr(j, "processar", processar)
    monkeypatch.setattr(j, "encomendar_textos_lajes", lambda *a, **k: None)
    monkeypatch.setattr(j, "otimizar_textos_lajes", lambda *a, **k: None)
    monkeypatch.setattr(j, "_etapa_protensao", lambda *a, **k: True)
    assert j.gerar_detalhamento() is not None
    assert sorted(d.nome.split(" ")[0] for d in e.documentos if oa.e_de_armadura(d)) == ["S1", "S12"]
    assert _doc(e, "S1").id == s1 and not _doc(e, "S1").desatualizado
    escolha["opcao"] = oa.TQS
    j.gerar_detalhamento()
    assert escolha["vistas"][-1] == oa.ESTRUCTO                    # a janela abre na opção em uso
    assert sorted(d.nome.split(" ")[0] for d in e.documentos if oa.e_de_armadura(d)) == ["P1", "S1"]


# --- o que a opção do TQS não completa --------------------------------------------------------------------------------
def test_lance_sem_armadura_do_tqs_sai_do_detalhe():
    """O TQS desenhou só o lance 1 de um pilar de dois: na opção dele o lance 2 não ganha barras do Estructo."""
    from test_tqs_armadura_pilares import DADOS, _lances

    from estructo.pilares import armacao as ap
    from estructo.tqs import armadura_pilares as tp
    so_o_1 = {**DADOS, "niveis": DADOS["niveis"][:2], "faixas": DADOS["faixas"][:2],
              "ferros": [f for f in DADOS["ferros"] if f["y"] < 171.0]}
    niveis = ["Fundacao", "Tipo 1", "Tipo 2"]
    lances = [dataclasses.replace(la, estribo_mm=5.0) for la in _lances()]
    arm = ap.armar_pilar(lances, fck=25.0, cobrimento=0.025, prolongamento_topo=0.4)
    with so_tqs.coletando():
        ficam, so_tqs_arm, _av = tp.armacao_importada(lances, arm, so_o_1, niveis)
    assert [la.nivel for la in ficam] == ["Tipo 1"]
    assert {n for p in so_tqs_arm.posicoes for n in p.lances} == {"Tipo 1"}
    todos, _misto, _av = tp.armacao_importada(lances, arm, so_o_1, niveis)
    assert [la.nivel for la in todos] == ["Tipo 1", "Tipo 2"]            # fora da opção, como sempre


def test_o_que_nao_se_importa_armado_vai_para_a_lista(sem_calculo):
    from types import SimpleNamespace
    pav = SimpleNamespace(nome="Tipo", escadas=[SimpleNamespace(nome="E10"), SimpleNamespace(nome="E2")], muros=[])
    (f,) = oa._nunca_importados(SimpleNamespace(pavimentos=[pav]))
    assert (f.situacao, f.tipo, f.onde, f.nome) == (so_tqs.FORA, "Escadas", "Tipo", "E2, E10")


# --- 1ª revisão: detalhe já editado, nomes e lista --------------------------------------------------------------------
def _texto_de(doc):
    return [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and getattr(o.anotacao, "texto", "")]


def _editar(doc):
    doc.verificacao = vf.EDITADA
    return copy.deepcopy(doc)


def test_editado_com_lances_do_estructo_nao_passa_por_armadura_do_tqs(sem_calculo):
    """O P1 editado traz um lance a mais que os do TQS: é detalhe do Estructo, vai para a guarda dele e o do TQS sai puro."""
    proj, e = _obra()
    _aplicar(e, oa.trocar(proj, e, oa.TQS))
    e.armaduras_guardadas = {}                                   # obra em que ninguém escolheu a opção
    p1 = _doc(e, "P1")
    p1.aplicacao["lances"] = [*p1.aplicacao["lances"], {**p1.aplicacao["lances"][0], "nivel": "Cobertura"}]
    editado = _editar(p1)
    outro = copy.deepcopy(e)
    _aplicar(e, oa.trocar(proj, e, oa.TQS))
    assert len(_doc(e, "P1").aplicacao["lances"]) == 1 and _doc(e, "P1").verificacao == vf.GERADA
    _aplicar(e, oa.trocar(proj, e, oa.ESTRUCTO))
    assert dtl.mesmo_desenho(_doc(e, "P1"), editado) and _doc(e, "P1").verificacao == vf.EDITADA
    proj2 = Projeto(obra=Obra("x"), edificios=[outro])           # direto à opção do Estructo: o editado é dela e fica
    _aplicar(outro, oa.trocar(proj2, outro, oa.ESTRUCTO))
    assert _doc(outro, "P1").verificacao == vf.EDITADA and not _doc(outro, "P1").aplicacao.get(oa.ANTERIOR)


def test_editado_do_elemento_que_nao_se_desenha_com_o_tqs_sai_e_fica_na_lista(sem_calculo, monkeypatch):
    proj, e = _obra()
    _aplicar(e, oa.trocar(proj, e, oa.TQS))
    e.armaduras_guardadas = {}
    _editar(_doc(e, "S1"))
    monkeypatch.setattr(oa, "_tipo_do_doc", lambda d, f=oa._tipo_do_doc: "Blocos" if d.nome.startswith("S1") else f(d))
    monkeypatch.setattr(dtl, "_sapatas", lambda *_a, **_k: ([], []))          # como o bloco de arranjo não coberto
    t = _aplicar(e, oa.trocar(proj, e, oa.TQS))
    assert "S1" not in [d.nome.split(" ")[0] for d in e.documentos]
    assert [f.situacao for f in t.faltas if f.nome == "S1"] == [so_tqs.FORA]


def test_a_face_da_laje_diz_de_quem_e_a_planta():
    from estructo.desenho import documento as dd
    _p, e = _obra()
    pav = e.pavimentos[1]
    pav.armadura_lajes_tqs = {"inferior": {"ferros": [], "avisos": []}}

    def planta(**a):
        d = dd.DocumentoDesenho(tipo="armadura_laje", nome="x", escala=50.0, niveis=[], objetos=[])
        d.pavimento_id, d.aplicacao = pav.id, {"tipo": "laje", **a}
        return d
    assert oa.do_tqs(e, planta(face="inferior")) and oa.do_tqs(e, planta(formato="fabricacao"))
    assert not oa.do_tqs(e, planta(face="superior"))
    assert not oa.do_tqs(e, planta(formato="tela")) and not oa.do_tqs(e, planta(formato="tipico"))


def test_o_gerado_depois_nao_apaga_o_editado_da_guarda(sem_calculo):
    proj, e = _obra()
    e.documentos, _ = dtl.gerar(proj, e, ("sapatas",), None, None, None, {}, {})
    editado = _editar(_doc(e, "S12"))
    _aplicar(e, oa.trocar(proj, e, oa.TQS))
    cm.aplicar(e, dtl.detalhar(proj, e, ("sapatas",)).diferenca)
    assert _doc(e, "S12").verificacao == vf.GERADA
    outro = copy.deepcopy(e)
    _aplicar(e, oa.trocar(proj, e, oa.ESTRUCTO))
    assert _doc(e, "S12").verificacao == vf.EDITADA and dtl.mesmo_desenho(_doc(e, "S12"), editado)
    _editar(_doc(outro, "S12"))                                  # os dois editados: nenhum se perde
    _aplicar(outro, oa.trocar(Projeto(obra=Obra("x"), edificios=[outro]), outro, oa.ESTRUCTO))
    assert [d["nome"] for d in oa._guardado(outro, oa.ESTRUCTO)["documentos"]] == [editado.nome]


@pytest.mark.parametrize("s1, s12", [("S99", "S12"), ("S12", "S1")])
def test_o_elemento_renomeado_acha_o_detalhe_editado(sem_calculo, s1, s12):
    proj, e = _obra()
    _aplicar(e, oa.trocar(proj, e, oa.TQS))
    editado = _editar(_doc(e, "S1"))
    _aplicar(e, oa.trocar(proj, e, oa.ESTRUCTO))
    sap = {s.nome: s for s in e.pavimentos[0].sapatas}
    sap["S1"].nome, sap["S12"].nome = s1, s12
    _aplicar(e, oa.trocar(proj, e, oa.TQS))
    volta = _doc(e, s1)
    assert volta.verificacao == vf.EDITADA and len(volta.objetos) == len(editado.objetos)
    assert [t.replace("S1", s1) for t in _texto_de(editado) if "S1" in t] == [t for t in _texto_de(volta) if s1 in t] != []
    assert [d.verificacao for d in e.documentos if d.nome.split(" ")[0] == s12 != s1] == []


def test_elemento_apagado_deixa_o_editado_na_guarda_e_na_lista(sem_calculo):
    proj, e = _obra()
    _aplicar(e, oa.trocar(proj, e, oa.TQS))
    _editar(_doc(e, "S1"))
    _aplicar(e, oa.trocar(proj, e, oa.ESTRUCTO))
    pav = e.pavimentos[0]
    pav.sapatas = [s for s in pav.sapatas if s.nome != "S1"]
    for _vez in range(2):
        t = _aplicar(e, oa.trocar(proj, e, oa.TQS))
        (f,) = [f for f in t.faltas if f.nome.split(" ")[0] == "S1"]
        assert "continua guardado" in f.motivo
        assert len(oa._guardado(e, oa.TQS)["documentos"]) == 1


def test_editado_com_a_forma_mudada_fica_marcado_e_na_lista(sem_calculo):
    from estructo.tqs import forma_importada as fi
    proj, e = _obra()
    pav = e.pavimentos[0]
    s1 = next(s for s in pav.sapatas if s.nome == "S1")
    s1.armadura_tqs[fi.CHAVE] = fi.assinatura("sapata", s1, pav, e)
    _aplicar(e, oa.trocar(proj, e, oa.TQS))
    _editar(_doc(e, "S1"))
    s1.altura += 0.10
    t = _aplicar(e, oa.trocar(proj, e, oa.TQS))
    assert _doc(e, "S1").desatualizado and _doc(e, "S1").verificacao == vf.EDITADA
    (f,) = [f for f in t.faltas if f.nome.split(" ")[0] == "S1"]
    assert f.situacao == so_tqs.INCOMPLETO and "fôrma mudou" in f.motivo


def test_importado_de_novo_o_editado_antigo_fica_marcado(sem_calculo):
    proj, e = _obra()
    _aplicar(e, oa.trocar(proj, e, oa.TQS))
    _editar(_doc(e, "S1"))
    _aplicar(e, oa.trocar(proj, e, oa.ESTRUCTO))
    s1 = next(s for s in e.pavimentos[0].sapatas if s.nome == "S1")
    nova = copy.deepcopy(oa._guardado(e, oa.TQS)["elementos"][s1.id]["armadura_tqs"])
    nova["ferros"][0]["qtd"] = 11
    s1.armadura_tqs = nova
    t = _aplicar(e, oa.trocar(proj, e, oa.TQS))
    assert s1.armadura_tqs["ferros"][0]["qtd"] == 11 and _doc(e, "S1").desatualizado
    assert any("importação anterior" in f.motivo for f in t.faltas)
    # gerar de novo, ou ir ao Estructo e voltar, não tira a marca nem o motivo (2ª revisão)
    for opcao in (oa.TQS, oa.ESTRUCTO, oa.TQS):
        t = _aplicar(e, oa.trocar(proj, e, opcao))
    assert _doc(e, "S1").desatualizado and any("importação anterior" in f.motivo for f in t.faltas)


@pytest.mark.parametrize("direto", [oa.TQS, oa.ESTRUCTO])
def test_editado_do_pilar_que_pede_processamento_continua_do_tqs(sem_calculo, monkeypatch, direto):
    """Pilar que a partida recusa: sem o detalhe puro para comparar, o editado com os ferros do TQS é do TQS nas duas trocas."""
    from estructo.aplicacoes import pilares_do_modelo as pm
    proj, e = _obra()
    _aplicar(e, oa.trocar(proj, e, oa.TQS))
    e.armaduras_guardadas = {}
    editado = _editar(_doc(e, "P1"))

    def recusa(*_a, **_k):
        raise pm.ArmacaoNaoCoberta("pilar em L")
    monkeypatch.setattr(pm, "lances_do_pilar", recusa)
    t = _aplicar(e, oa.trocar(proj, e, direto))
    if direto == oa.TQS:
        assert [f.situacao for f in t.faltas if f.nome.split(" ")[0] == "P1"] == [so_tqs.INCOMPLETO]
    else:
        assert _doc(e, "P1").aplicacao[oa.ANTERIOR] and _doc(e, "P1").desatualizado
        assert not oa._guardado(e, oa.ESTRUCTO)["documentos"]
        _aplicar(e, oa.trocar(proj, e, oa.TQS))
    assert _doc(e, "P1").verificacao == vf.EDITADA and dtl.mesmo_desenho(_doc(e, "P1"), editado)


def test_detalhe_do_estructo_tirado_entra_na_lista_e_continua_nela(sem_calculo):
    """Punção, viga de rigidez e o que mais o Estructo desenha: sai e aparece, também ao gerar de novo."""
    proj, e = _obra()
    e.documentos, _ = dtl.gerar(proj, e, ("sapatas",), None, None, None, {}, {})
    d = copy.deepcopy(_doc(e, "S12"))
    d.id, d.nome, d.aplicacao = "x" * 32, "VR1", {**d.aplicacao, "tipo": "viga_rigidez"}
    e.documentos.append(d)
    for _vez in range(2):
        t = _aplicar(e, oa.trocar(proj, e, oa.TQS))
        assert [(f.situacao, f.nome) for f in t.faltas if f.nome == "VR1"] == [(so_tqs.FORA, "VR1")]
        assert "VR1" not in [d.nome for d in e.documentos]


def test_estacas_dos_blocos_na_lista():
    from types import SimpleNamespace
    pav = SimpleNamespace(nome="Fundação", blocos=[SimpleNamespace(nome="B2"), SimpleNamespace(nome="B1")])
    (f,) = oa._nunca_importados(SimpleNamespace(pavimentos=[pav]))
    assert (f.tipo, f.nome) == ("Estacas", "estacas de B1, B2")


@pytest.mark.parametrize("nivel, do_tqs", [("Terreo", True), ("Cobertura", False)])
def test_pilar_desenhado_por_lance_decide_pelo_nivel(nivel, do_tqs):
    """«Lance 2» num documento só dele: um lance como o do TQS, mas de um nível que o TQS não armou, é do Estructo."""
    proj, e = _obra()
    with so_tqs.coletando():
        puros, _av = dtl._pilares(proj, e)
    puro = next(d for d in puros if d.nome.split(" ")[0] == "P1")
    puro.aplicacao["lances"][0]["nivel"] = "Terreo"
    outro = copy.deepcopy(puro)
    outro.id, outro.nome = "y" * 32, "P1 Lance 2"
    outro.aplicacao["lances"][0]["nivel"] = nivel
    assert (oa._com_outra_armadura(e, [outro], puros) == set()) is do_tqs


def test_tela_e_tipico_de_laje_que_saem_aparecem_na_lista():
    _proj, e = _obra()
    from estructo.desenho import documento as dd
    docs = [dd.DocumentoDesenho(nome=n, tipo="armadura_laje", pavimento_id=e.pavimentos[1].id, aplicacao={"tipo": "laje", "formato": fo})
            for n, fo in (("Tela", "tela"), ("Furo", "tipico"), ("Planta", "planta"))]
    assert [(f.situacao, f.tipo, f.nome) for f in oa._dos_detalhes_tirados(e, docs)] == [(oa.FORA, "Lajes", "Tela"), (oa.FORA, "Lajes", "Furo")]
