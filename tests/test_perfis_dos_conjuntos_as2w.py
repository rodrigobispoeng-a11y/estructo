"""AS.2w (D-4570): a marca própria do perfil principal dos conjuntos soldados e o desenho único dos iguais.

Contas à mão com o galpão da MET.20c: 6 pilares HP 250 × 62,0 iguais, todos com a placa de base típica, e 8 peças de viga W 310 × 38,7 com chapa de topo. Uma
chapa soldada num pilar, sem furo, muda o conjunto e não muda o perfil."""
from __future__ import annotations

import copy

import pytest
from test_pecas_soldadas_met25 import _chapa
from test_pecas_soldadas_met25 import obra as _obra  # noqa: F401

from estructo.aco import conjuntos_soldados as cs
from estructo.aco import fabricacao as fb
from estructo.aco import numeracao as nu
from estructo.aplicacoes import exportar_cnc as ec
from estructo.aplicacoes import lancar_pecas as lp
from estructo.aplicacoes import metalica_desenho as md
from estructo.aplicacoes import metalica_escala as ms
from estructo.aplicacoes import metalica_refazer as mr
from estructo.aplicacoes import numerar_pecas as np_
from estructo.desenho import comandos_documento as cd
from estructo.desenho import etapas_detalhamento as etapas
from estructo.desenho import folha as fl
from estructo.desenho import verificacao as vf
from estructo.modelo import Criterio
from estructo.modelo import comandos as cm
from estructo.modelo import marcas_fixas as mf


@pytest.fixture
def obra(_obra):  # noqa: F811
    """Com o prefixo PF nos perfis, comum aos pilares e às vigas (D-4570); sem ele, o de cada um sai da peça, pm1 e vm1 (AS.2z)."""
    p, e, *_ = _obra
    p.criterios = [*(c for c in p.criterios if c.chave != "metalicas_prefixo_perfil"), Criterio("metalicas_prefixo_perfil", "PF")]
    return _obra


@pytest.fixture
def com_chapa(obra):
    """P1 com uma chapa na face: 5 pilares PM.1 e 1 PM.2, com o mesmo perfil."""
    p, e, h, _v = obra
    _chapa(obra, (-0.1, 1.0), (0.1, 1.3), espessura=12.5)
    return p, e, h


def _texto(doc) -> str:
    return "\n".join(o.anotacao.texto for o in doc.objetos if o.anotacao is not None)


# --- a marca ------------------------------------------------------------------------------------------------------------
def test_o_perfil_igual_em_dois_conjuntos_tem_uma_marca_so(com_chapa):
    p, e, _h = com_chapa
    f = fb.fabricacao(e, p.criterios)
    assert sorted((m.quantidade, m.perfil) for m in f.pilares) == [(1, "PF1"), (5, "PF1")]
    assert [(q.marca, q.quantidade, len(q.conjuntos)) for q in f.perfis] == [("PF1", 6, 2), ("PF2", 8, 1)]


def test_as_marcas_das_pecas_e_das_chapas_nao_mudam(com_chapa):
    p, e, _h = com_chapa
    f = fb.fabricacao(e, p.criterios)
    assert {m.marca for m in f.marcas} == {"PM.1", "PM.2", "VM.1"} and not any(x.startswith("PF") for x in f.chapas.values())


def test_a_peca_sem_nada_soldado_fica_so_com_a_marca_dela(obra):
    p, e, _h, _v = obra
    f = fb.fabricacao(e, [Criterio("metalicas_detalhe_ligacao", fb.SIMPLES)])       # a chapa simples vai soldada no pilar: a viga sai só com os furos
    assert all(not m.peca.partes and not m.perfil for m in f.vigas) and all(m.perfil for m in f.pilares)


def _marca_do_perfil(c: fb.Conjunto) -> tuple:
    return cs.perfil_sozinho(c, cs.so_o_perfil(c)).chave


def _barra(perfil: str, *furos, **k) -> fb.Conjunto:
    return fb.Conjunto(fb.BARRA, "b", "B", perfil, "ASTM A36", 0.0, 1000.0, furos=tuple(fb.Furo(*x) for x in furos), **k)


def test_a_mesma_barra_lida_da_outra_ponta_e_a_mesma_e_a_espelhada_nao():
    """Furo de 18 a 100 mm da ponta e 40 acima do meio da alma do U: girado meia volta em torno da largura, vai a 1000 − 100 = 900 mm e −40."""
    u = 'U 10" × 22,77'
    assert _marca_do_perfil(_barra(u, ("u", 100.0, 0.0, 40.0, 18.0))) == _marca_do_perfil(_barra(u, ("u", 900.0, 0.0, -40.0, 18.0)))
    assert _marca_do_perfil(_barra(u, ("u", 100.0, 0.0, 40.0, 18.0))) != _marca_do_perfil(_barra(u, ("u", 900.0, 0.0, 40.0, 18.0)))


def test_o_perfil_i_nao_muda_com_a_ponta_nem_com_o_lado():
    w = "W 310 × 38,7"
    chaves = {_marca_do_perfil(_barra(w, ("u", s, 0.0, v, 21.0))) for s in (100.0, 900.0) for v in (-60.0, 60.0)}
    assert len(chaves) == 1 and _marca_do_perfil(_barra(w, ("u", 110.0, 0.0, 60.0, 21.0))) not in chaves


def test_a_funcao_nao_separa_o_perfil_e_o_aco_sim():
    w = "W 310 × 38,7"
    viga, pilar = (fb.Conjunto(x, "b", "B", w, "ASTM A36", 0.0, 1000.0) for x in (fb.VIGA, fb.PILAR))
    assert _marca_do_perfil(viga) == _marca_do_perfil(pilar) != _marca_do_perfil(fb.Conjunto(fb.VIGA, "b", "B", w, "ASTM A572 Gr. 50", 0.0, 1000.0))


# --- o desenho ----------------------------------------------------------------------------------------------------------
def test_um_desenho_para_os_dois_conjuntos(com_chapa):
    p, e, _h = com_chapa
    pelos_dois = [md.peca_simples(e, p.criterios, m) for m in ("PM.1", "PM.2")]
    assert [d.nome for d in pelos_dois] == ["Perfil PF1"] * 2
    a = pelos_dois[0].aplicacao
    assert a["quantidade"] == 6 and set(a["elementos"]) == {x.id for x in e.pilares}
    f = {m.marca: m.quantidade for m in fb.fabricacao(e, p.criterios).pilares}
    assert f"SÓ O PERFIL DOS CONJUNTOS PM.1 ({f['PM.1']}×) E PM.2 ({f['PM.2']}×)" in _texto(pelos_dois[0]).replace("\n", " ")


def test_o_desenho_do_conjunto_diz_a_marca_do_perfil(com_chapa):
    p, e, _h = com_chapa
    docs = {d.nome: d for d in md.documentos(e, p.criterios)[0]}
    assert all("Perfil PF1 / Aço" in _texto(docs[x]) for x in ("PM.1", "PM.2")) and "Perfil PF2 / Aço" in _texto(docs["VM.1"])
    assert not any(x.startswith("Perfil ") for x in docs)                     # o do perfil só sai a pedido


def _com_outro_perfil(pilar) -> list:
    lances = copy.deepcopy(pilar.lances)
    for x in lances:
        x.perfil = "HP 250 × 85,0"
    return lances


def _so_do_perfil(e) -> list:
    return [d for d in e.documentos if d.aplicacao.get("peca_simples")]


def _antigos(p, e, h, monkeypatch, *marcas) -> dict:
    """Os desenhos só do perfil como saíam antes: um por conjunto, com a marca dele."""
    with monkeypatch.context() as m:
        m.setattr(fb._Montador, "_marcar_os_perfis", lambda s: None)
        for x in marcas:
            h.executar(cm.criar(e, md.peca_simples(e, p.criterios, x)))
    assert [d.nome for d in _so_do_perfil(e)] == [f"Perfil {x}" for x in marcas]
    return {d.nome: d.id for d in _so_do_perfil(e)}


def _na_folha(e, h, ident: str) -> None:
    folha = fl.folha_nova_para(e, ident)
    e.folhas.append(folha)
    h.executar(fl.inserir_vista(e, folha.id, ident))


def _editar(e, h, ident: str) -> None:
    doc = copy.deepcopy(next(d for d in e.documentos if d.id == ident))
    next(o for o in doc.objetos if o.anotacao is not None and "Aço A" in o.anotacao.texto).anotacao.texto = "GALVANIZADO"
    h.executar(vf.alterar_detalhe(e, ident, objetos=doc.objetos))


def _escala(e, h, ident: str, n: int) -> None:
    doc = next(d for d in e.documentos if d.id == ident)
    h.executar(cm.alterar(e, ident, aplicacao=doc.aplicacao | {ms.ESCOLHIDA: n}))


@pytest.mark.parametrize("so_as_folhas", [False, True])
def test_os_desenhos_de_antes_viram_um_no_lugar(com_chapa, monkeypatch, so_as_folhas):
    """Fica o que está na folha, com o mesmo id, a vista e a escala escolhida; um desfazer devolve os dois."""
    p, e, h = com_chapa
    ids = _antigos(p, e, h, monkeypatch, "PM.1", "PM.2")
    _na_folha(e, h, ids["Perfil PM.2"])
    _escala(e, h, ids["Perfil PM.2"], 30)
    antes = copy.deepcopy((e.documentos, e.vistas_folha))
    r = (etapas.estrutura_metalica_nas_folhas if so_as_folhas else etapas.estrutura_metalica)(p, e)
    h.executar(r.diferenca)
    doc, = _so_do_perfil(e)
    assert (doc.id, doc.nome, doc.escala, doc.aplicacao["marca"], doc.aplicacao["quantidade"]) == (ids["Perfil PM.2"], "Perfil PF1", 30, "PF1", 6)
    assert [(v.documento_id, v.escala) for v in e.vistas_folha] == [(doc.id, 30)] and not doc.desatualizado and not any("Perfil P" in a for a in r.avisos)
    h.desfazer()
    assert (e.documentos, e.vistas_folha) == antes


def test_o_gerado_que_sai_da_folha_e_dito(com_chapa, monkeypatch):
    p, e, h = com_chapa
    ids = _antigos(p, e, h, monkeypatch, "PM.1", "PM.2")
    for i in ids.values():
        _na_folha(e, h, i)
    r = etapas.estrutura_metalica(p, e)
    h.executar(r.diferenca)
    assert len(e.vistas_folha) == len(_so_do_perfil(e)) == 1 and "Perfil PM.2: saiu da folha; o perfil dele está no desenho Perfil PF1" in r.avisos


def test_o_desenho_antigo_editado_troca_de_nome_e_guarda_a_edicao(com_chapa, monkeypatch):
    """Fica ele, com ⚠, e não nasce outro; refeito do modelo, fica em dia."""
    p, e, h = com_chapa
    ids = _antigos(p, e, h, monkeypatch, "PM.1", "PM.2")
    _editar(e, h, ids["Perfil PM.2"])
    h.executar(etapas.estrutura_metalica(p, e).diferenca)
    doc, = _so_do_perfil(e)
    assert (doc.id, doc.nome, doc.desatualizado) == (ids["Perfil PM.2"], "Perfil PF1", True) and "GALVANIZADO" in _texto(doc)
    refeito = copy.deepcopy(doc)
    cd.aplicar(refeito, mr.refazer(e, p.criterios, doc).diferenca)
    h.executar(vf.alterar_detalhe(e, doc.id, objetos=refeito.objetos, aplicacao=refeito.aplicacao))
    r = etapas.estrutura_metalica(p, e)
    h.executar(r.diferenca)
    doc, = _so_do_perfil(e)
    assert (doc.nome, doc.desatualizado, doc.aplicacao["quantidade"]) == ("Perfil PF1", False, 6) and "GALVANIZADO" in _texto(doc)


def test_dois_editados_do_mesmo_perfil_ficam_com_aviso(com_chapa, monkeypatch):
    p, e, h = com_chapa
    for i in _antigos(p, e, h, monkeypatch, "PM.1", "PM.2").values():
        _editar(e, h, i)
    for _ in range(2):
        r = etapas.estrutura_metalica(p, e)
        h.executar(r.diferenca)
        assert [d.nome for d in _so_do_perfil(e)] == ["Perfil PF1", "Perfil PM.2"]
        assert [a for a in r.avisos if a.startswith("Perfil PM.2: editado ou verificado; o perfil dele agora está no desenho Perfil PF1")]


def test_refazer_ou_trocar_a_escala_antes_de_detalhar(com_chapa, monkeypatch):
    """O nome e a marca continuam os de antes até o detalhamento, que os troca juntos; a troca de escala não conta como edição."""
    p, e, h = com_chapa
    ids = _antigos(p, e, h, monkeypatch, "VM.1")
    h.executar(ms.trocar(e, p.criterios, ids["Perfil VM.1"], 30))
    doc, = _so_do_perfil(e)
    assert (doc.nome, doc.aplicacao["marca"], doc.escala, doc.verificacao) == ("Perfil VM.1", "VM.1", 30, vf.GERADA)
    _editar(e, h, doc.id)
    novo = copy.deepcopy(_so_do_perfil(e)[0])
    cd.aplicar(novo, mr.refazer(e, p.criterios, novo).diferenca)
    assert novo.aplicacao["marca"] == "VM.1" and "GALVANIZADO" in _texto(novo)
    h.executar(etapas.estrutura_metalica(p, e).diferenca)
    doc, = _so_do_perfil(e)
    assert (doc.nome, doc.aplicacao["marca"], doc.escala) == ("Perfil PF2", "PF2", 30)


def test_a_copia_com_outro_nome_nao_se_mexe(com_chapa):
    p, e, h = com_chapa
    h.executar(cm.criar(e, md.peca_simples(e, p.criterios, "PM.1")))
    copia = copy.deepcopy(_so_do_perfil(e)[0])
    copia.id, copia.nome, copia.verificacao = "copia", "Perfil do pilar, para orçamento", vf.EDITADA
    h.executar(cm.criar(e, copia))
    h.executar(etapas.estrutura_metalica(p, e).diferenca)
    assert {d.nome for d in _so_do_perfil(e)} == {"Perfil PF1", copia.nome}


@pytest.fixture
def dois_perfis_de_viga(com_chapa):
    """O último pilar com um perfil mais alto: as peças de viga que chegam nele ficam mais curtas, e uma viga do modelo tem trechos de dois perfis."""
    p, e, h = com_chapa
    h.executar(cm.alterar(e, e.pilares[-1].id, lances=_com_outro_perfil(e.pilares[-1])))
    f = fb.fabricacao(e, p.criterios)
    tres, quatro = (next(q for q in f.perfis if q.marca == x) for x in ("PF3", "PF4"))
    assert set(tres.elementos) & set(quatro.elementos) and [c.marca for c in (*tres.conjuntos, *quatro.conjuntos)] == ["VM.1", "VM.2"]
    return p, e, h


def test_so_o_desenho_pedido_se_repete(dois_perfis_de_viga):
    """O do outro perfil da mesma viga não sai sem ser pedido, nem volta depois de apagado."""
    p, e, h = dois_perfis_de_viga
    h.executar(cm.criar(e, md.peca_simples(e, p.criterios, "VM.1")))
    for _ in range(2):
        h.executar(etapas.estrutura_metalica(p, e).diferenca)
        assert [d.nome for d in _so_do_perfil(e)] == ["Perfil PF3"]


def test_detalhar_um_conjunto_so_nao_mexe_no_desenho_de_outro_perfil(dois_perfis_de_viga):
    p, e, h = dois_perfis_de_viga
    for x in ("VM.1", "VM.2"):
        h.executar(cm.criar(e, md.peca_simples(e, p.criterios, x)))
    ids = {d.nome: d.id for d in _so_do_perfil(e)}
    for x in ("VM.2", "PM.1"):
        h.executar(etapas.estrutura_metalica(p, e, md.Escolha(desenhos=frozenset({x}))).diferenca)
        assert {d.nome: d.id for d in _so_do_perfil(e)} == ids


@pytest.mark.parametrize("editar, antigo", [(False, False), (True, False), (False, True)])
def test_dois_perfis_nas_mesmas_vigas_trocam_de_numero(dois_perfis_de_viga, obra, editar, antigo):  # noqa: F811
    """Os dois pilares das pontas altos: PF3 e PF4 ficam nas mesmas 4 vigas, com 2 mm de diferença. Furos num terceiro pilar criam
    mais um perfil e empurram os números; as vigas não mudam, e cada desenho segue o perfil dele, no lugar. `antigo`: sem os trechos, que os desenhos de antes não dizem."""
    p, e, h = dois_perfis_de_viga
    h.executar(cm.alterar(e, e.pilares[0].id, lances=_com_outro_perfil(e.pilares[0])))
    for x in ("VM.1", "VM.2"):
        h.executar(cm.criar(e, md.peca_simples(e, p.criterios, x)))
    um, dois = _so_do_perfil(e)
    assert set(um.aplicacao["elementos"]) == set(dois.aplicacao["elementos"]) and [um.nome, dois.nome] == ["Perfil PF3", "Perfil PF4"]
    for d in (um, dois):
        _na_folha(e, h, d.id)
        if editar:
            _editar(e, h, d.id)
    if antigo:
        for d in _so_do_perfil(e):
            del d.aplicacao["trechos"]

    def medidas() -> dict:
        return {f"Perfil {q.marca}": round(q.peca.comprimento, 1) for q in fb.fabricacao(e, p.criterios).perfis}
    eram = {d.id: medidas()[d.nome] for d in _so_do_perfil(e)}
    h.executar(lp.parafusos(e, obra[3], (6.0, 2.0), lp.ValoresDosParafusos(linhas=1, passo_h=0.13, onde=lp.FACE_DA_FRENTE)).diferenca)
    r = etapas.estrutura_metalica(p, e)
    h.executar(r.diferenca)
    docs = _so_do_perfil(e)
    assert {d.id: medidas()[d.nome] for d in docs} == eram and {d.nome for d in docs} == {"Perfil PF4", "Perfil PF5"}
    assert {v.documento_id for v in e.vistas_folha} == set(eram) and not any("apague" in x or "saiu da folha" in x for x in r.avisos)


@pytest.mark.parametrize("perfis_numerados", [False, True])
def test_na_obra_numerada_a_marca_que_nao_foi_guardada_e_provisoria(com_chapa, obra, monkeypatch, perfis_numerados):  # noqa: F811
    """Numerada antes da AS.2w, sem marca de perfil guardada, ou com o perfil surgido depois de numerar: o desenho da viga não passa a ser o de um pilar."""
    p, e, h = com_chapa

    def altos():
        for k in (0, -1):
            h.executar(cm.alterar(e, e.pilares[k].id, lances=_com_outro_perfil(e.pilares[k])))
    if perfis_numerados:
        h.executar(np_.numerar(e, p.criterios))
        altos()
    else:
        altos()
        with monkeypatch.context() as m:
            m.setattr(fb._Montador, "_marcar_os_perfis", lambda s: None)
            h.executar(np_.numerar(e, p.criterios))
    f = fb.fabricacao(e, p.criterios)
    for m in f.vigas:
        h.executar(cm.criar(e, md.peca_simples(e, p.criterios, m.marca)))

    def medidas() -> dict:
        return {q.marca: (q.peca.perfil, round(q.peca.comprimento, 1)) for q in fb.fabricacao(e, p.criterios).perfis}
    eram = {d.id: medidas()[d.aplicacao["marca"]] for d in _so_do_perfil(e)}
    nomes = {d.nome for d in _so_do_perfil(e)}
    h.executar(lp.parafusos(e, obra[3], (6.0, 2.0), lp.ValoresDosParafusos(linhas=1, passo_h=0.13, onde=lp.FACE_DA_FRENTE)).diferenca)
    h.executar(etapas.estrutura_metalica(p, e).diferenca)
    assert len(eram) == 2 and {d.id: medidas()[d.aplicacao["marca"]] for d in _so_do_perfil(e)} == eram and {d.nome for d in _so_do_perfil(e)} != nomes


def test_detalhar_um_conjunto_nao_troca_o_nome_dos_outros(com_chapa, monkeypatch):
    p, e, h = com_chapa
    ids = _antigos(p, e, h, monkeypatch, "PM.1", "PM.2", "VM.1")
    h.executar(etapas.estrutura_metalica(p, e, md.Escolha(desenhos=frozenset({"VM.1"}))).diferenca)
    assert {d.nome: d.id for d in _so_do_perfil(e)} == {"Perfil PM.1": ids["Perfil PM.1"], "Perfil PM.2": ids["Perfil PM.2"], "Perfil PF2": ids["Perfil VM.1"]}


def test_detalhar_elementos_tambem_troca_o_nome(com_chapa, monkeypatch):
    """O comando «Detalhar elementos», que não passa pela etapa da estrutura metálica."""
    from estructo.aplicacoes import detalhar as dtl
    p, e, h = com_chapa
    ids = _antigos(p, e, h, monkeypatch, "PM.1", "PM.2")
    h.executar(dtl.detalhar(p, e, ("metalicas",)).diferenca)
    assert [(d.id, d.nome) for d in _so_do_perfil(e)] == [(ids["Perfil PM.1"], "Perfil PF1")]


def test_com_a_marca_guardada_o_desenho_fica_mesmo_com_as_pecas_trocadas(com_chapa):
    """As vigas apagadas e lançadas de novo têm outro id; a marca PF2 é a mesma."""
    p, e, h = com_chapa
    h.executar(np_.numerar(e, p.criterios))
    h.executar(cm.criar(e, md.peca_simples(e, p.criterios, "VM.1")))
    ident = _so_do_perfil(e)[0].id
    _na_folha(e, h, ident)
    for pav in e.pavimentos:
        for v in pav.vigas:
            v.id = f"novo{v.id}"
    h.executar(etapas.estrutura_metalica(p, e).diferenca)
    assert [(d.id, d.nome) for d in _so_do_perfil(e)] == [(ident, "Perfil PF2")] and e.vistas_folha


def test_o_desenho_segue_o_perfil_quando_o_numero_provisorio_muda(com_chapa):
    """O pilar de outro perfil toma o PF2, que era o das vigas: o desenho da viga continua o dela, com o número novo, no mesmo lugar."""
    p, e, h = com_chapa
    h.executar(cm.criar(e, md.peca_simples(e, p.criterios, "VM.1")))
    antes = copy.deepcopy(_so_do_perfil(e)[0])
    _na_folha(e, h, antes.id)
    h.executar(cm.alterar(e, e.pilares[-1].id, lances=_com_outro_perfil(e.pilares[-1])))
    h.executar(etapas.estrutura_metalica(p, e).diferenca)
    doc, = _so_do_perfil(e)
    assert antes.nome == "Perfil PF2" and doc.nome in ("Perfil PF3", "Perfil PF4") and doc.id == antes.id == e.vistas_folha[0].documento_id
    assert "W 310 × 38,7" in _texto(doc)


def test_a_escala_do_desenho_do_perfil_e_so_dele(com_chapa):
    p, e, h = com_chapa
    h.executar(etapas.estrutura_metalica(p, e).diferenca)
    h.executar(cm.criar(e, md.peca_simples(e, p.criterios, "PM.2")))
    doc = next(d for d in e.documentos if d.nome == "Perfil PF1")
    n = 15 if doc.escala != 15 else 25
    h.executar(ms.trocar(e, p.criterios, doc.id, n))
    h.executar(etapas.estrutura_metalica(p, e).diferenca)
    assert next(d for d in e.documentos if d.nome == "Perfil PF1").escala == n


# --- numerar ------------------------------------------------------------------------------------------------------------
def test_numerar_guarda_a_marca_do_perfil(com_chapa):
    p, e, h = com_chapa
    h.executar(np_.numerar(e, p.criterios))
    linhas = {x.marca: x for x in np_.linhas(e, p.criterios)}
    assert (linhas["PF1"].classe, linhas["PF1"].situacao, linhas["PF1"].quantidade) == (mf.PERFIL, nu.FIXA, 6)
    assert linhas["PF1"].descricao.startswith("HP 250 × 62,0") and "chapa" not in linhas["PF1"].descricao
    assert np_.avisos_da_central(p, e) == []


def test_soldar_outra_chapa_muda_o_conjunto_e_nao_o_perfil(com_chapa, obra):
    p, e, h = com_chapa
    h.executar(np_.numerar(e, p.criterios))
    _chapa(obra, (-0.1, 3.0), (0.1, 3.2), espessura=9.5)
    f = fb.fabricacao(e, p.criterios)
    assert {q.marca: q.quantidade for q in f.perfis} == {"PF1": 6, "PF2": 8} and not any(x.classe == mf.PERFIL for x in f.numeracao.mudadas)


def test_trocar_a_marca_do_perfil_leva_o_desenho(com_chapa):
    p, e, h = com_chapa
    h.executar(np_.numerar(e, p.criterios))
    h.executar(etapas.estrutura_metalica(p, e).diferenca)
    h.executar(cm.criar(e, md.peca_simples(e, p.criterios, "PM.1")))
    h.executar(np_.trocar_marca(e, mf.PERFIL, "PF1", "P-10", p.criterios))
    docs = {d.nome: d for d in e.documentos}
    assert "Perfil P-10" in docs and "Perfil PF1" not in docs and docs["PM.1"].desatualizado and docs["PM.2"].desatualizado and not docs["VM.1"].desatualizado
    h.executar(etapas.estrutura_metalica(p, e).diferenca)
    assert "Perfil P-10 / Aço" in _texto(next(d for d in e.documentos if d.nome == "PM.1"))


# --- o CNC --------------------------------------------------------------------------------------------------------------
def test_um_arquivo_para_o_perfil_dos_dois_conjuntos(com_chapa):
    p, e, _h = com_chapa
    linhas = {x.marca: x for x in ec.linhas(e, p.criterios)}
    x = linhas["PF1"]
    assert x.quantidade == 6 and sorted(x.conjuntos) == ["PM.1", "PM.2"] and sorted(d.conjuntos for d in x.lugares) == [1, 5] and not {"PM.1", "PM.2"} & linhas.keys()
    conjuntos, fora = ec.lista(list(linhas.values()), [x])
    assert {c.marca: c.principal.marca for c in conjuntos} == {"PM.1": "PF1", "PM.2": "PF1"} and not fora
