"""SF.3 (23/12/2026): «Atualizar folha» e a emissão refazem os cortes do edifício e a locação geral pelo modelo de agora,
e a marca «Desatualizada» só aparece na folha que mostra o que mudou.

Oráculo: contas à mão sobre o modelo de `tests.test_elementos_fisicos._modelo` (V2 no eixo x = 3, 14 × 40, topo na cota
3,00 na primeira ocorrência do Tipo) e as listas de folhas marcadas escritas à mão.
"""
import dataclasses
from types import SimpleNamespace as NS

import pytest

from estructo.desenho import cortes_edificio as ce
from estructo.desenho import documento as dd
from estructo.desenho import planta_folha as plf
from estructo.modelo import CortePlanta, Obra, Projeto, adicionar_edificio
from estructo.modelo import comandos as cmd
from estructo.modelo import elementos as el
from estructo.modelo import emissao as em
from estructo.modelo import invalidacao as inv
from estructo.modelo.emissao import Folha, VistaFolha
from estructo_ui.principal.referencias import ReferenciasExternasMixin
from tests.test_elementos_fisicos import _modelo, _pav


@pytest.fixture
def ctx():
    projeto = Projeto(obra=Obra("X", autores=["A"]))
    e = adicionar_edificio(projeto, _modelo())
    tipo, terreo = _pav(e, "Tipo"), _pav(e, "Térreo")
    corte = CortePlanta("A", (-1.0, 2.0), (7.0, 2.0), "edificio", 2.0)
    e.cortes = [corte]
    doc = ce.documento(e, corte)
    planta_tipo = dd.DocumentoDesenho(plf.TIPO_PLANTA, "Planta", pavimento_id=tipo.id,
                                      aplicacao={"tipo": plf.APLICACAO, "dxf": "", "objetos": []})
    planta_terreo = dd.DocumentoDesenho(plf.TIPO_PLANTA, "Planta", pavimento_id=terreo.id,
                                        aplicacao={"tipo": plf.APLICACAO, "dxf": "", "objetos": []})
    for d in (doc, planta_tipo, planta_terreo):
        e.documentos.append(d)
    folhas = NS(cortes=Folha("Cortes", "Cortes"), perspectivas=Folha("Perspectivas", "Perspectivas"),
                tipo=Folha("Formas — Tipo", "Formas", pavimento_id=tipo.id),
                terreo=Folha("Formas — Térreo", "Formas", pavimento_id=terreo.id))
    e.folhas += [folhas.cortes, folhas.perspectivas, folhas.tipo, folhas.terreo]
    e.vistas_folha += [VistaFolha(folhas.cortes.id, doc.id, doc.escala), VistaFolha(folhas.tipo.id, planta_tipo.id),
                       VistaFolha(folhas.terreo.id, planta_terreo.id)]
    return NS(projeto=projeto, e=e, h=cmd.Historico(projeto), tipo=tipo, terreo=terreo, corte=corte, doc=doc, f=folhas)


def _marcadas(e):
    return [f.titulo for f in e.folhas if f.desatualizada]


def _janela(c):
    def executar(dif):
        c.h.executar(dif)
        return True
    return NS(projeto=c.projeto, statusBar=lambda: NS(showMessage=lambda *a: None), _executar_dominio=executar)


def _fundo_da_v2(doc):
    """O menor z (m) da seção da V2 da primeira ocorrência do Tipo (topo em 3,00) no desenho guardado."""
    camada = ce.camadas_do_corte()["secao"][0]
    caixas = [[p[:2] for p in x.get_points()] for x in plf.dxf_do_documento(doc).modelspace().query("LWPOLYLINE")
              if x.dxf.layer == camada]
    vigas = [k for k in caixas if max(p[1] for p in k) == pytest.approx(3000.0, abs=0.5)
             and max(p[0] for p in k) - min(p[0] for p in k) == pytest.approx(140.0, abs=0.5)]
    assert len(vigas) == 1
    return min(p[1] for p in vigas[0]) / 1000.0


def test_atualizar_refaz_o_corte_do_edificio(ctx):
    """A V2 passa de 40 para 60 cm: o fundo no corte desce de 3,00 − 0,40 = 2,60 para 3,00 − 0,60 = 2,40."""
    c = ctx
    v2 = next(v for v in c.tipo.vigas if v.nome == "V2")
    assert _fundo_da_v2(c.doc) == pytest.approx(2.60)
    c.h.executar(cmd.alterar(c.e, v2.id, h=0.60))
    assert "Cortes" in _marcadas(c.e)
    j = _janela(c)
    assert ReferenciasExternasMixin.refazer_plantas_das_folhas(j, c.e, [c.f.cortes.id]) == 1
    doc = next(d for d in c.e.documentos if d.id == c.doc.id)
    assert _fundo_da_v2(doc) == pytest.approx(2.40)
    assert (doc.aplicacao["corte_id"], doc.aplicacao["corte"]) == (c.corte.id, "A")       # segue ligado ao corte
    assert ce.folha_do_corte(c.e, c.corte.id) is c.f.cortes
    assert ReferenciasExternasMixin.refazer_plantas_das_folhas(j, c.e, [c.f.cortes.id]) == 0      # já em dia
    c.h.desfazer()
    assert _fundo_da_v2(next(d for d in c.e.documentos if d.id == c.doc.id)) == pytest.approx(2.60)


def test_corte_apagado_do_edificio_deixa_o_desenho(ctx):
    c = ctx
    c.e.cortes = []
    assert ReferenciasExternasMixin.refazer_plantas_das_folhas(_janela(c), c.e, [c.f.cortes.id]) == 0


def test_corte_com_a_marca_do_mesmo_modelo_nao_e_refeito(ctx, monkeypatch):
    c = ctx
    j = _janela(c)
    entrada = plf.entrada_do_modelo(c.projeto, c.e)
    ReferenciasExternasMixin.refazer_plantas_das_folhas(j, c.e, [c.f.cortes.id], entrada=entrada)
    monkeypatch.setattr(ce, "refeito", lambda *a, **k: pytest.fail("refez sem precisar"))
    assert ReferenciasExternasMixin.refazer_plantas_das_folhas(j, c.e, [c.f.cortes.id],
                                                               entrada=plf.entrada_do_modelo(c.projeto, c.e)) == 0


def test_processo_da_emissao_tambem_refaz_o_corte(ctx):
    from estructo.desenho import emitir as emt
    from estructo_ui.principal import desenhos_da_folha as ddf
    c = ctx
    assert emt._refeitos_no_processo(c.e, [c.f.cortes]) == {c.f.cortes.id: [c.doc.id]}
    v2 = next(v for v in c.tipo.vigas if v.nome == "V2")
    c.h.executar(cmd.alterar(c.e, v2.id, h=0.60))
    dxf = ddf.refeito(c.projeto, c.e, c.f.cortes, c.e.vistas_folha[0], c.doc)
    assert not plf.mesmo_desenho(c.doc, dxf)


def test_locacao_geral_acompanha_o_pilar(ctx, monkeypatch):
    """A locação geral guardada é trocada pela do modelo de agora (o desenho é o de `formas_entrega`)."""
    import ezdxf

    from estructo.desenho import gerar_folhas as gf

    def ponto(x):
        dxf = ezdxf.new("R2018")
        dxf.modelspace().add_line((0, 0), (x, 1000))
        return dxf
    c = ctx
    doc = plf.documento(plf.TIPO_LOCACAO_GERAL, "Locação geral dos eixos", ponto(5000), 200, c.terreo.id)
    c.e.documentos.append(doc)
    c.e.vistas_folha.append(VistaFolha(c.f.terreo.id, doc.id, 200))
    monkeypatch.setattr(gf, "dxf_da_locacao_geral", lambda e, p: ponto(7000) if p is c.terreo else None)
    j = _janela(c)
    j.planta_para_folha = lambda *a, **k: (_ for _ in ()).throw(ValueError("fora do teste"))
    assert ReferenciasExternasMixin.refazer_plantas_das_folhas(j, c.e, [c.f.terreo.id]) == 1
    assert plf.mesmo_desenho(next(d for d in c.e.documentos if d.id == doc.id), ponto(7000))


def test_cota_e_carga_nao_marcam_cortes_nem_perspectivas(ctx):
    c = ctx
    c.h.executar(cmd.criar(c.e, el.DesenhoPlanta(tipo="Texto", pontos=[(1.0, 1.0)], texto="obs"), c.tipo.id))
    assert _marcadas(c.e) == ["Formas — Tipo"]
    itens = [[em.FORMA, "CargaPontual", "C1"], [em.ANOTACAO, "Eixo", ""], [em.FORMA, "Viga", "V1"]]
    assert inv._que_a_folha_mostra(c.f.cortes, itens, {}) == [[em.FORMA, "Viga", "V1"]]
    assert inv._que_a_folha_mostra(c.f.tipo, itens, {}) == itens
    c.h.executar(cmd.alterar(c.e, c.tipo.vigas[0].id, h=0.60))
    assert _marcadas(c.e) == ["Cortes", "Perspectivas", "Formas — Tipo"]


def test_cota_nao_pede_revisao_da_folha_de_cortes_emitida(ctx):
    c = ctx
    for f in (c.f.cortes, c.f.tipo):
        em.emitir(f, "23/12/2026")
    c.h.executar(cmd.criar(c.e, el.DesenhoPlanta(tipo="Texto", pontos=[(1.0, 1.0)], texto="obs"), c.tipo.id))
    assert (c.f.cortes.status, c.f.tipo.status) == (em.EMITIDA, em.ATUALIZAR)


def test_pavimento_encartado_marca_a_folha_que_o_leva(ctx):
    """A planta do Tipo encartada na folha do Térreo: mudar o Tipo marca também a do Térreo."""
    c = ctx
    encarte = dd.DocumentoDesenho(plf.TIPO_PLANTA, "Encarte", pavimento_id=c.tipo.id,
                                  aplicacao={"tipo": plf.APLICACAO, "dxf": "", "objetos": []})
    c.e.documentos.append(encarte)
    c.e.vistas_folha.append(VistaFolha(c.f.terreo.id, encarte.id))
    c.h.executar(cmd.alterar(c.e, c.tipo.vigas[0].id, h=0.60))
    assert _marcadas(c.e) == ["Cortes", "Perspectivas", "Formas — Tipo", "Formas — Térreo"]


def test_mudar_a_linha_do_corte(ctx):
    c = ctx
    movido = dataclasses.replace(c.corte, a=(-1.0, 3.0), b=(7.0, 3.0))
    inv.marcar_cortes(c.e, c.e, [c.corte], [c.corte])
    assert _marcadas(c.e) == []
    inv.marcar_cortes(c.e, c.e, [c.corte], [movido])
    assert _marcadas(c.e) == ["Cortes", "Formas — Tipo", "Formas — Térreo"]
    assert em.descricao_desatualizada(c.f.cortes) == "Alterado detalhamento do corte A"
    assert em.descricao_desatualizada(c.f.tipo) == "Alteradas as anotações da planta"


def test_corte_local_marca_so_a_planta_dele_e_o_novo_nao_marca_a_folha_de_cortes(ctx):
    c = ctx
    local = CortePlanta("B", (0.0, 1.0), (1.0, 1.0))
    inv.marcar_cortes(c.e, c.tipo, [], [local])
    assert _marcadas(c.e) == ["Formas — Tipo"]
    em.marcar_em_dia(c.f.tipo)
    inv.marcar_cortes(c.e, c.e, [c.corte], [c.corte, CortePlanta("C", (0.0, 0.0), (0.0, 4.0), "edificio")])
    assert _marcadas(c.e) == ["Formas — Tipo", "Formas — Térreo"]


def test_tela_editar_o_corte_marca_as_folhas_e_desfazer_tambem(qtbot, ctx):
    from estructo_ui.janela_principal import JanelaPrincipal
    c = ctx
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(c.projeto)
    assert j._editar_corte(c.corte.id, (-1.0, 3.0), (7.0, 3.0), 2.0)
    assert _marcadas(c.e) == ["Cortes", "Formas — Tipo", "Formas — Térreo"]
    for f in c.e.folhas:
        em.marcar_em_dia(f)
    j.pilha_desfazer.undo()
    assert c.e.cortes[0].a == (-1.0, 2.0)
    assert _marcadas(c.e) == ["Cortes", "Formas — Tipo", "Formas — Térreo"]


def test_terreno_mudado_refaz_a_locacao_geral_e_nao_o_corte(ctx):
    """O terreno é um desenho do pavimento (referência externa): a marca da locação geral muda com ele; a do corte do
    edifício, que só lê a estrutura, não."""
    c = ctx
    geral = NS(tipo=plf.TIPO_LOCACAO_GERAL, pavimento_id=c.terreo.id, aplicacao={})
    vista = NS(escala=200)

    def chaves():
        entrada = plf.entrada_do_modelo(c.projeto, c.e)
        return (plf.chave_de_entrada(entrada, geral, vista, c.f.terreo),
                plf.chave_de_entrada(entrada, c.doc, vista, c.f.cortes))
    antes = chaves()
    c.terreo.desenhos.append(el.DesenhoPlanta(tipo="Texto", pontos=[(1.0, 1.0)], texto="terreno"))
    depois = chaves()
    assert antes[0] != depois[0] and antes[1] == depois[1]


def test_corte_que_nao_pega_nada_nao_derruba_e_a_folha_segue_desatualizada(qtbot, ctx):
    from estructo.desenho import emitir as emt
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.principal import desenhos_da_folha as ddf
    c = ctx
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(c.projeto)
    assert j._editar_corte(c.corte.id, (100.0, 100.0), (110.0, 100.0), 2.0)
    guardado = c.doc.aplicacao["dxf"]
    assert j.atualizar_folhas(c.e, [c.f.cortes.id]) == []
    assert c.f.cortes.desatualizada and c.doc.aplicacao["dxf"] == guardado
    assert "não pega nenhum elemento" in j.statusBar().currentMessage()
    emt._DESENHO_DO_PROCESSO = ddf.refeito                # o caminho do processo da emissão
    try:
        assert emt._refazer_aqui(c.projeto, c.e, c.f.cortes, [c.doc.id]) == []
    finally:
        emt._DESENHO_DO_PROCESSO = None


def test_cortes_automaticos_marcam_as_plantas_que_ja_existiam(qtbot, monkeypatch, ctx):
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas.gerar_detalhamento import JanelaGerarDetalhamento
    c = ctx
    c.e.cortes = []
    c.e.folhas.remove(c.f.cortes)
    c.e.vistas_folha.pop(0)
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(c.projeto)

    def escolher(self):
        self.marcar({"cortes"})
        self.atualizar_desatualizadas.setChecked(False)
        return 1
    monkeypatch.setattr(JanelaGerarDetalhamento, "exec", escolher)
    assert j.gerar_detalhamento() is not None
    assert len(c.e.cortes) == 4 and sorted(_marcadas(c.e)) == ["Formas — Tipo", "Formas — Térreo"]


def test_planta_posta_na_folha_de_cortes_e_marcada_pela_cota(ctx):
    c = ctx
    c.e.vistas_folha[1].folha_id = c.f.cortes.id
    c.h.executar(cmd.criar(c.e, el.DesenhoPlanta(tipo="Texto", pontos=[(1.0, 1.0)], texto="obs"), c.tipo.id))
    assert "Cortes" in _marcadas(c.e)
