"""P.6h3: detalhe padrão da cortina de estacas (corte típico e estacas pelo FundaCalc num documento, com os níveis
alinhados; viga de coroamento pelo detalhador de vigas; pedidos do Eng. Rodrigo de 27/11/2026).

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


def test_dois_documentos_por_trecho():
    r, docs = _docs()
    assert [d.nome for d in docs] == ["CE1 ESTACAS", "CE1 VIGA DE COROAMENTO"]
    assert [d.aplicacao["parte"] for d in docs] == ["estaca", "viga"]
    # todos «cortina»: pasta Contenções e chave própria (a viga não vira «sem elemento» no detalhamento das vigas)
    assert all(d.aplicacao["tipo"] == "cortina" for d in docs)
    assert all(ar.e_contencao(d) for d in docs)
    assert docs[0].aplicacao["formato"] == "FundaCalc" and docs[1].tipo == "armadura_viga"
    assert all(d.aplicacao["cortina"]["cortina_id"] == "CE1" for d in docs)


def test_corte_com_os_niveis_absolutos():
    r, docs = _docs()
    t = r.trechos[0]
    tx = _textos(docs[0])
    assert "+0,00" in tx and "-6,00" in tx
    assert f"{-(6.0 + t.ficha):.2f}".replace(".", ",") in tx
    assert "600" in tx                                     # H em cm


def _y_texto(doc, texto):
    return next(o.anotacao.pontos[0][1] for o in doc.objetos if o.anotacao is not None and o.anotacao.texto == texto)


def test_corte_alinhado_aos_niveis_do_detalhe_das_estacas():
    """«Mantenha os níveis do detalhe alinhados» (27/11/2026). Oráculo: no detalhe do FundaCalc o valor do nível fica
    0,8 mm de papel acima da linha (`_Folha.nivel`, texto pelo canto de baixo); a 1:50, 0,8 mm = 0,04 m. A face de baixo
    da viga no corte cai na linha do «-0,75m» e o pé da estaca do corte na do «-12,97m» (as duas vistas a 1:50)."""
    from estructo.aplicacoes.sapata_desenho import N_SECAO
    r, docs = _docs()
    doc = docs[0]
    pe = f"{-(6.0 + r.trechos[0].ficha):.2f}".replace(".", ",")
    y_arr = _y_texto(doc, "-0,75m") - 0.04
    y_pe = _y_texto(doc, f"{pe}m") - 0.04
    polis = [o.primitiva.pontos for o in doc.objetos if o.nivel == N_SECAO and o.primitiva is not None]
    viga = next(p for p in polis if max(x for x, _ in p) - min(x for x, _ in p) == pytest.approx(0.80))
    estaca = next(p for p in polis if max(x for x, _ in p) - min(x for x, _ in p) == pytest.approx(0.60))
    assert min(y for _, y in viga) == pytest.approx(y_arr, abs=1e-6)
    assert min(y for _, y in estaca) == pytest.approx(y_pe, abs=1e-6)
    # o corte fica à esquerda do detalhe das estacas
    assert max(x for x, _ in viga) < _texto_obj(doc, "-0,75m").pontos[0][0]


def _texto_obj(doc, texto):
    return next(o.anotacao for o in doc.objetos if o.anotacao is not None and o.anotacao.texto == texto)


def test_titulos_no_padrao_da_viga():
    """«Compatibilize os tamanhos de texto dos títulos» e «diminua um pouco esses títulos (mesmo tamanho de títulos de
    detalhes de vigas e pilares)» (27/11/2026): corte, estacas e viga com o título de 4 mm do detalhe de pilares
    (`pilar_detalhe.T_TITULO` = 0,4 cm), complemento 3 mm (o «80/75» das vigas) na mesma base, sem o cabeçalho do FundaCalc."""
    from estructo.aplicacoes import pilar_detalhe as pd
    from estructo.aplicacoes import viga_desenho as vd
    r, docs = _docs()
    est, viga = docs
    tx = _textos(est)
    assert not any(t.startswith("ARMAÇÃO DAS ESTACAS") or t.startswith("FundaCalc v") for t in tx)
    t_viga = _texto_obj(viga, "CE1 VIGA DE COROAMENTO")
    t_corte, t_est = _texto_obj(est, "CE1 CORTE TÍPICO"), _texto_obj(est, "CE1 ESTACAS ø60")
    assert t_corte.altura_texto == t_est.altura_texto == pytest.approx(t_viga.altura_texto)
    assert t_viga.altura_texto == pytest.approx(pd.T_TITULO * 10.0) == pytest.approx(4.0)
    # 27/11/2026, Eng. Rodrigo («sim»): o detalhador de vigas também com 4 mm (antes 6,8 mm)
    assert vd.T_TITULO == pytest.approx(pd.T_TITULO)
    assert t_corte.pontos[0][1] == pytest.approx(t_est.pontos[0][1])
    assert _texto_obj(est, "x11").altura_texto == pytest.approx(_texto_obj(viga, "80/75").altura_texto)
    # o título do corte termina antes do das estacas
    assert t_corte.pontos[0][0] + cd._largura_titulo(50, "CE1 CORTE TÍPICO", "(ESCALA 1:50)") < t_est.pontos[0][0]


def test_estaca_arrasada_no_fundo_da_viga():
    r, docs = _docs()
    tx = _textos(docs[0])
    assert "DA VIGA" in tx and "-0,75m" in tx
    assert "ARRANQUE 40Ø = 65 cm NA VIGA" in tx            # 40 × 1,6 = 64 → 65 (múltiplo de 5)


def test_viga_de_coroamento_pelo_detalhador_de_vigas():
    r, docs = _docs()
    app = docs[1].aplicacao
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
    app = docs[1].aplicacao
    assert len(app["apoios_elevacao"]) == r.trechos[0].n_estacas == 6


def test_detalhar_elementos_gera_e_refaz_sem_mudanca():
    from estructo.aplicacoes import detalhar as dtl
    from estructo.modelo import comandos as cm
    proj, ed, c = _caso()
    _gama_na_ficha(proj, ed)
    calculadas = {}
    docs, avisos = dtl.gerar(proj, ed, ("cortinas",), cortinas=calculadas)
    assert [d.nome for d in docs] == ["CE1 ESTACAS", "CE1 VIGA DE COROAMENTO"]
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
    assert len(ed.vistas_folha) == 2
    em.salvar_folha(ed.folhas[0])
    r = emt.emitir(proj, ed, [ed.folhas[0].id], tmp_path, "27/11/2026")
    assert sorted(p.rsplit(".", 1)[1] for p in r.arquivos) == ["dxf", "pdf"]
    textos = {t.dxf.text for t in ezdxf.readfile(next(p for p in r.arquivos if p.endswith(".dxf"))).query("TEXT")}
    assert {"CE1 ESTACAS", "CE1 VIGA DE COROAMENTO", "27/11/2026"} <= textos


def test_os_detalhes_abrem_no_editor_de_armaduras(qtbot):
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    r, docs = _docs()
    for d in docs:
        j = JanelaDocumentoProjeto(d)
        qtbot.addWidget(j)
        assert j.botao_verificar.isEnabled() and "Gerada" in j.estado.text()
        j.salvar_e_verificar()
        assert j.verificar_pedido and j.result() == 1
