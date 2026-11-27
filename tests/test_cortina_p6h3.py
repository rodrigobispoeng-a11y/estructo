"""P.6h3: detalhe padrão da cortina de estacas (corte típico, estacas pelo FundaCalc, viga de coroamento pelo detalhador
de vigas, pedido do Eng. Rodrigo de 27/11/2026).

Conferência à mão, caso do P.6h2 (`test_cortina_p6h2._caso`: planta na cota 0,00, H = 6,00, viga 80×75, estacas ø60
justapostas C/60 numa linha de 6 m, critérios padrão do app com γ 1,4 na ficha):
- níveis: topo +0,00; fundo da escavação 0,00 − 6,00 = −6,00; arrasamento 0,00 − 0,75 = −0,75; pé = −(6,00 + ficha);
- viga de coroamento de b/2 antes da 1ª estaca a b/2 depois da última: 6,00 + 0,80 = 6,80 m; barras de cobrimento a
  cobrimento (c = 5 cm): 6,80 − 0,10 = 6,70 m → C = 670;
- 11 estacas (6,00 / 0,60 + 1) são os 11 apoios da elevação, com a largura ø60 cada;
- estribo de 4 ramos (D-406 das vigas): 2 estribos iguais por posição → quantidade = 2 × posições do motor.
"""
import pytest

from estructo.aplicacoes import cortina_desenho as cd
from estructo.desenho import arvore_detalhes as ar
from estructo.fundacoes.cortinas import dimensionamento as dc
from test_cortina_p6h2 import _caso, _gama_na_ficha


def _docs(**k):
    proj, ed, c = _caso(**k)
    _gama_na_ficha(proj, ed)
    r = dc.dimensionar_cortina(ed, c, proj)
    assert r.erro is None, r.erro
    return r, cd.documentos_da_cortina(c, r, 0.0)


def _textos(doc):
    return [t for o in doc.objetos if o.anotacao is not None for t in [getattr(o.anotacao, "texto", None)] if t]


def test_tres_documentos_por_trecho():
    r, docs = _docs()
    assert [d.nome for d in docs] == ["CE1 CORTE", "CE1 ESTACAS", "CE1 VIGA DE COROAMENTO"]
    assert [d.aplicacao["parte"] for d in docs] == ["corte", "estaca", "viga"]
    # todos «cortina»: pasta Contenções e chave própria (a viga não vira «sem elemento» no detalhamento das vigas)
    assert all(d.aplicacao["tipo"] == "cortina" for d in docs)
    assert all(ar.e_contencao(d) for d in docs)
    assert docs[1].aplicacao["formato"] == "FundaCalc" and docs[2].tipo == "armadura_viga"
    assert all(d.aplicacao["cortina"]["cortina_id"] == "CE1" for d in docs)


def test_corte_com_os_niveis_absolutos():
    r, docs = _docs()
    t = r.trechos[0]
    tx = _textos(docs[0])
    assert "+0,00" in tx and "-6,00" in tx
    assert f"{-(6.0 + t.ficha):.2f}".replace(".", ",") in tx
    assert "600" in tx                                     # H em cm


def test_estaca_arrasada_no_fundo_da_viga():
    r, docs = _docs()
    tx = _textos(docs[1])
    assert "DA VIGA" in tx and "-0,75m" in tx
    assert "ARRANQUE 40Ø = 65 cm NA VIGA" in tx            # 40 × 1,6 = 64 → 65 (múltiplo de 5)


def test_viga_de_coroamento_pelo_detalhador_de_vigas():
    r, docs = _docs()
    app = docs[2].aplicacao
    assert len(app["apoios_elevacao"]) == 11
    assert all(a["s1"] - a["s0"] == pytest.approx(0.60) for a in app["apoios_elevacao"])
    assert app["comprimento_elevacao"] == pytest.approx(6.80)
    pos = {p["marca"]: p for p in app["posicoes"]}
    assert all(p["elemento"] == "CE1-VC" for p in pos.values())
    assert (pos[1]["face"], pos[1]["quantidade"], pos[1]["bitola_mm"], pos[1]["comprimento_cm"]) == ("sup", 5, 16.0, 670)
    assert (pos[2]["face"], pos[2]["quantidade"], pos[2]["comprimento_cm"]) == ("inf", 5, 670)
    est = next(p for p in r.trechos[0].detalhe["posicoes"] if p.get("papel") == "viga_estribo")
    assert pos[3]["quantidade"] == 2 * int(est["quantidade"]) and pos[3]["bitola_mm"] == 8.0
    assert pos[4]["quantidade"] == 8 and pos[4]["bitola_mm"] == 12.5


def test_espacada_tambem_detalha():
    r, docs = _docs(tipologia="Espaçada", espacamento=1.20)
    app = docs[2].aplicacao
    assert len(app["apoios_elevacao"]) == r.trechos[0].n_estacas == 6


def test_detalhar_elementos_gera_e_refaz_sem_mudanca():
    from estructo.aplicacoes import detalhar as dtl
    from estructo.modelo import comandos as cm
    proj, ed, c = _caso()
    _gama_na_ficha(proj, ed)
    calculadas = {}
    docs, avisos = dtl.gerar(proj, ed, ("cortinas",), cortinas=calculadas)
    assert [d.nome for d in docs] == ["CE1 CORTE", "CE1 ESTACAS", "CE1 VIGA DE COROAMENTO"]
    assert all(d.pavimento_id == ed.pavimentos[0].id for d in docs)
    assert set(calculadas) == {"CE1"} and calculadas["CE1"].erro is None
    assert any(a.startswith("Cortinas de estacas (MuroCalc): CE1: ") for a in avisos)   # os avisos do app seguem
    res = dtl.detalhar(proj, ed, ("cortinas",))
    assert sorted(res.novos) == sorted(d.nome for d in docs)
    cm.aplicar(ed, res.diferenca)
    de_novo = dtl.detalhar(proj, ed, ("cortinas",))
    assert sorted(de_novo.iguais) == sorted(d.nome for d in docs) and not de_novo.novos and not de_novo.refeitos
    # o detalhamento das vigas não toma a viga de coroamento por viga sem elemento
    assert "CE1 VIGA DE COROAMENTO" not in dtl.detalhar(proj, ed, ("vigas",)).sem_elemento


def test_secante_vira_aviso_sem_detalhe():
    from estructo.aplicacoes import detalhar as dtl
    proj, ed, c = _caso(tipologia="Secante", espacamento=0.45, largura_viga=0.80)
    docs, avisos = dtl.gerar(proj, ed, ("cortinas",))
    assert docs == [] and any("CE1: não detalhada" in a for a in avisos)


def test_global_detalha_as_cortinas_com_as_fundacoes():
    from estructo import execucao_global as eg
    assert "cortinas" in eg.tipos_a_detalhar(("fundacoes",))


def test_janela_de_calculo_da_cortina(qtbot):
    from estructo_ui.janelas.calculo_cortina import JanelaCalculoCortina
    proj, ed, c = _caso()
    _gama_na_ficha(proj, ed)
    j = JanelaCalculoCortina(proj, ed, ed.pavimentos[0].id, c)
    qtbot.addWidget(j)
    itens = [j.tabela.item(i, 1).text() for i in range(j.tabela.rowCount())]
    assert {"Estacas", "Ficha", "Comprimento da estaca", "Armadura da estaca", "Deslocamento do topo"} <= set(itens)
    ficha = j.tabela.item(itens.index("Ficha"), 2).text()
    assert ficha.startswith(f"{j.resultado.trechos[0].ficha:.2f}".replace(".", ","))
    assert "Situação: " + j.resultado.estado in j.resumo.text()
    assert j.hipoteses.count() == len(j.resultado.hipoteses)


def test_fluxo_ate_a_emissao(tmp_path):
    """Detalhar → verificar → montar na folha de fundações → emitir DXF e PDF com o carimbo do dia; a estaca e a viga
    de coroamento são documentos (elementos da tabela geral) separados."""
    import ezdxf

    from estructo.aplicacoes import detalhar as dtl
    from estructo.desenho import emitir as emt
    from estructo.desenho import montagem as mo
    from estructo.desenho import verificacao as vf
    from estructo.modelo import comandos as cm
    from estructo.modelo import emissao as em
    proj, ed, c = _caso()
    _gama_na_ficha(proj, ed)
    cm.aplicar(ed, dtl.detalhar(proj, ed, ("cortinas",)).diferenca)
    for d in list(ed.documentos):
        cm.aplicar(ed, vf.verificar(ed, d.id))
    assert all(d.verificacao == vf.VERIFICADA for d in ed.documentos)
    ed.folhas.append(em.Folha("Cortina CE1", "Armação de fundações", "A1", ed.pavimentos[0].id,
                              fase=em.LIBERADO_OBRA))
    m = mo.montar(ed, [ed.folhas[0].id])
    assert m.nao_couberam == []
    cm.aplicar(ed, m.diferenca)
    assert len(ed.vistas_folha) == 3
    em.salvar_folha(ed.folhas[0])
    r = emt.emitir(proj, ed, [ed.folhas[0].id], tmp_path, "27/11/2026")
    assert sorted(p.rsplit(".", 1)[1] for p in r.arquivos) == ["dxf", "pdf"]
    textos = {t.dxf.text for t in ezdxf.readfile(next(p for p in r.arquivos if p.endswith(".dxf"))).query("TEXT")}
    assert {"CE1 ESTACAS", "CE1 VIGA DE COROAMENTO", "27/11/2026"} <= textos


def test_os_tres_detalhes_abrem_no_editor_de_armaduras(qtbot):
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    r, docs = _docs()
    for d in docs:
        j = JanelaDocumentoProjeto(d)
        qtbot.addWidget(j)
        assert j.botao_verificar.isEnabled() and "Gerada" in j.estado.text()
        j.salvar_e_verificar()
        assert j.verificar_pedido and j.result() == 1
