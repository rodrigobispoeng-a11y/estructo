"""P.6h8: cortina atirantada (linhas de tirantes do app, item 8.47; D-686).

Oráculos:
- ficha, esforços, deslocamento, armadura e fases: a mesma cortina no MuroCalc (commit c02aea7) com a tabela de linhas
  digitada e o botão «Gerar» da aba Fases (`cortina.tirantes.gerar_fases`), pelo `tools/comparar_cortina_murocalc.py`
  (caso C11, 28/11/2026); números do app, sem ajuste; o deslocamento com a tolerância da D-663;
- força no tirante, à mão (estática, item 8.47 do app): T = R_h·s_t/cos α, com R_h a reação por metro da fase final;
  resistência do bulbo π·D_b·L_b·q_s/FS = π · 0,15 · 6 · 150/1,5 = 282,74 kN (NBR 5629:2018, B.2.4.1, provisório);
- fases (gerador do app, NBR 11682:2009, 8.3 g): folga 0,50 m → escava até 2,50, tirante 1, escava até 5,50, tirante
  2, final; folga 1,00 m → escava até 3,00 e 6,00;
- atirantada e travada pelas lajes (P.6h8b, D-688): a mesma no MuroCalc com a aba Fases editada (caso C12).
"""
import math

import pytest

from estructo.fundacoes.cortinas import dimensionamento as dc
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto, arquivo
from estructo.modelo import cortinas as ct

# a linha nova do app (α 15°, A_s 804 mm², E 205 GPa) nas unidades internas (rad, m², MPa)
LINHA = dict(alpha=math.radians(15.0), s_t=2.5, L_l=8.0, L_b=6.0, D_b=0.15, q_s=150.0, A_s=804e-6, E_s=205000.0,
             f_yk=1050.0, P0=200.0)


def _caso(linhas=((2.0,), (5.0,)), pavimentos=None, **k):
    pavs = pavimentos or [Pavimento("Fundação", 0.0, 3.0, "Fundação")]
    ed = Edificio("Cortina", "Residencial", pavimentos=pavs)
    proj = Projeto(edificios=[ed])
    d = dict(nome="CE1", id="CE1", pontos=[(0.0, 0.0), (6.0, 0.0)], tipologia="Justaposta", diametro=0.60,
             espacamento=0.60, altura_escavacao=8.0, gama=18.0, phi=math.radians(30.0), coesao=0.0, sobrecarga=10.0,
             metodo="Rankine", integrado=False, gama_sat=20.0, largura_viga=ct.largura_viga_inicial(0.60, None),
             linhas_tirante=[ct.LinhaTirante(z=z, **LINHA) for (z,) in linhas])
    d.update(k)
    c = ct.CortinaEstacas(**d)
    ed.pavimentos[-1].cortinas.append(c)
    return proj, ed, c


def _fases(r):
    return [f["nome"] for f in r.projeto_app["segments"][0]["cortina"]["fases"]]


def test_atirantada_igual_ao_murocalc():
    # rel=1e-6 (Eng. Rodrigo, 28/11/2026): entre processadores o BLAS muda a 7ª casa (104,058316 × 104,058297 kN·m).
    proj, ed, c = _caso()
    r = dc.dimensionar_cortina(ed, c, proj)
    assert r.erro is None, r.erro
    t = r.trechos[0]
    res = t.analise["resumo"]
    assert _fases(r) == ["1: escavação até 2,50 m", "Tirante 1", "3: escavação até 5,50 m", "Tirante 2", "Final"]
    assert t.n_estacas == 11
    assert t.ficha == pytest.approx(2.8500000000000014, rel=1e-6)
    assert t.Md == pytest.approx(104.05829674071845, rel=1e-6)
    assert t.Vd == pytest.approx(72.18834507453268, rel=1e-6)
    assert res["Mk"] == pytest.approx(74.3273548147989, rel=1e-6)
    assert res["deslocamento"]["delta"] == pytest.approx(0.015833065995062044, rel=1e-4)   # D-663
    a = t.armadura
    assert (a["n"], a["diameter"], a["espiral"]["diameter"], a["espiral"]["passo"]) == (15, 10.0, 8.0, 0.10)
    assert t.estado == dc.ATENDE
    assert "atirantada" in r.hipoteses[0] and "D-686" in r.hipoteses[0]


def test_forca_no_tirante_e_bulbo_a_mao():
    proj, ed, c = _caso()
    r = dc.dimensionar_cortina(ed, c, proj)
    an = r.trechos[0].analise
    final = [f for f in an["resumo"]["fases"] if f.get("final")][-1]
    reacao = {x["linha"]: x["Rk_m"] for x in final["reacoes"]}
    checks = {x["verificacao"]: x for x in an["geotecnia"]["checks"]}
    bulbo = math.pi * 0.15 * 6.0 * 150.0 / 1.5
    assert bulbo == pytest.approx(282.7433388230814, rel=1e-12)
    for k in (1, 2):
        arr = checks[f"Tirante linha {k}: arrancamento"]
        assert arr["limite"] == pytest.approx(bulbo, rel=1e-12)
        # a envoltória das fases: na final, T = R_h·s_t/cos α (a linha 1 governa na final, como o app mostra)
        assert arr["valor"] >= reacao[k] * 2.5 / math.cos(math.radians(15.0)) - 1e-9
    assert checks["Tirante linha 1: arrancamento"]["valor"] == pytest.approx(
        reacao[1] * 2.5 / math.cos(math.radians(15.0)), rel=1e-9)


def test_folga_da_fase_pelo_criterio():
    proj, ed, c = _caso()
    proj.criterios.append(Criterio("cortinas_folga_fase_tirante", 1.0, "edifício", ed.id))
    r = dc.dimensionar_cortina(ed, c, proj)
    assert r.erro is None, r.erro
    assert _fases(r) == ["1: escavação até 3,00 m", "Tirante 1", "3: escavação até 6,00 m", "Tirante 2", "Final"]


def test_sem_tirantes_nada_muda():
    proj, ed, c = _caso(linhas=())
    r = dc.dimensionar_cortina(ed, c, proj)
    assert r.projeto_app["segments"][0]["cortina"].get("linhas_tirante") in (None, [])
    assert r.hipoteses == dc.HIPOTESES


PAVS_SUBSOLOS = (("Fundação", -9.0, 1.0, "Fundação"), ("Subsolo 03", -8.0, 2.94, "Subsolo"),
                 ("Subsolo 02", -6.0, 2.0, "Subsolo"), ("Subsolo 01", -3.0, 3.0, "Subsolo"), ("Térreo", 0.0, 3.0, "Térreo"))


def _caso_com_lajes(**k):
    proj, ed, c = _caso(pavimentos=[Pavimento(*p) for p in PAVS_SUBSOLOS], integrado=True, **k)
    c.linhas_tirante[1].carater = "Permanente"
    return proj, ed, c


def test_atirantada_e_travada_igual_ao_murocalc():
    """P.6h8b (D-688), caso C12 do `tools/comparar_cortina_murocalc.py` (28/11/2026): as linhas de C11, a de 5,00 m
    permanente, e as lajes do Térreo (0), Subsolo 01 (3,00) e Subsolo 02 (6,00); o Subsolo 03 no fundo não trava. No
    MuroCalc, «Gerar» e a aba Fases editada à mão: a «Final» do gerador vira a escavação até 8,00 m com as duas
    linhas, e a final tem as três lajes rígidas e só a linha permanente, em repouso. Números do app, sem ajuste."""
    proj, ed, c = _caso_com_lajes()
    r = dc.dimensionar_cortina(ed, c, proj)
    assert r.erro is None, r.erro
    fases = r.projeto_app["segments"][0]["cortina"]["fases"]
    assert [f["nome"] for f in fases] == ["1: escavação até 2,50 m", "Tirante 1", "3: escavação até 5,50 m",
                                          "Tirante 2", "5: escavação até 8,00 m", "Travada pelas lajes"]
    assert [a.get("linha") for a in fases[4]["apoios"]] == [1, 2]
    final = fases[-1]
    assert final["final"] and final["tipo_empuxo"] == "repouso"
    assert [(a["tipo"], a["cota"]) for a in final["apoios"]] == [("laje", 0.0), ("laje", 3.0), ("laje", 6.0),
                                                                 ("tirante", 5.0)]
    t = r.trechos[0]
    res = t.analise["resumo"]
    assert t.ficha == pytest.approx(3.700000000000001, rel=1e-6)
    assert t.Md == pytest.approx(103.51631381503222, rel=1e-6)
    assert t.Vd == pytest.approx(104.35438524583056, rel=1e-6)
    assert res["Mk"] == pytest.approx(73.94022415359444, rel=1e-6)
    assert res["deslocamento"]["delta"] == pytest.approx(0.01580210442614359, rel=1e-4)   # D-663
    a = t.armadura
    assert (a["n"], a["diameter"], a["espiral"]["diameter"], a["espiral"]["passo"]) == (15, 10.0, 8.0, 0.10)
    assert "travada pelas lajes" in r.hipoteses[0] and "D-688" in r.hipoteses[0]


def test_atirantada_e_travada_todas_provisorias_saem_na_final():
    """Com as duas linhas provisórias, a final só tem as lajes (D-688)."""
    proj, ed, c = _caso_com_lajes()
    c.linhas_tirante[1].carater = "Provisório"
    r = dc.dimensionar_cortina(ed, c, proj)
    assert r.erro is None, r.erro
    final = r.projeto_app["segments"][0]["cortina"]["fases"][-1]
    assert [a["tipo"] for a in final["apoios"]] == ["laje"] * 3


def test_linha_de_tirantes_na_laje_e_recusada():
    proj, ed, c = _caso_com_lajes(linhas=((2.0,), (3.0,)))
    r = dc.dimensionar_cortina(ed, c, proj)
    assert r.erro is not None and "coincide com a laje do Subsolo 01" in r.erro


@pytest.mark.parametrize("campo, valor", [("z", 8.5), ("z", -0.1), ("alpha", math.pi / 2), ("s_t", 0.0), ("P0", -1.0),
                                          ("D_b", 0.0), ("carater", "Eterno"), ("fixacao", "Cola")])
def test_validacao_das_linhas(campo, valor):
    _proj, _ed, c = _caso()
    assert not ct.validar_cortina(c, "c")
    setattr(c.linhas_tirante[1], campo, valor)
    assert any(p.caminho == f"c.linhas_tirante[1].{campo}" for p in ct.validar_cortina(c, "c"))


def test_unidades_do_app():
    """Conversão só na borda (ADR-0001): α 15° → 15, A_s 804e-6 m² → 804 mm², E 205000 MPa → 205 GPa."""
    d = ct.linha_para_app(ct.LinhaTirante(z=2.0, **LINHA))
    assert (d["alpha"], d["A_s"], d["E_s"], d["f_yk"]) == pytest.approx((15.0, 804.0, 205.0, 1050.0))
    assert (d["carater"], d["fixacao"]) == ("provisoria", "rosca")
    assert "q_s" in d and "D_b" in d
    assert "q_s" not in ct.linha_para_app(ct.LinhaTirante(q_s=None))


def test_arquivo_guarda_as_linhas(tmp_path):
    proj, _ed, c = _caso()
    c.linhas_tirante[0].q_s = None
    lido = arquivo.abrir(arquivo.salvar(proj, tmp_path / "c.estr"))
    c2 = lido.edificios[0].pavimentos[0].cortinas[0]
    assert c2.linhas_tirante == c.linhas_tirante
    assert isinstance(c2.linhas_tirante[0], ct.LinhaTirante)


# --- tela -----------------------------------------------------------------------------------------------------------
def test_janela_de_tirantes(qtbot):
    """A tabela: linha nova com os padrões do app; z abaixo do fundo é erro; remover tira a linha."""
    from estructo_ui.janelas.tirantes_cortina import COLUNAS, JanelaTirantesCortina
    _proj, _ed, c = _caso(linhas=())
    j = JanelaTirantesCortina(c)
    qtbot.addWidget(j)
    assert [j.tabela.horizontalHeaderItem(i).text() for i in range(j.tabela.columnCount())] == list(COLUNAS)
    assert j.tabela.rowCount() == 0 and not j.barra.botao_aplicar.isEnabled()
    j.adicionar()
    j.adicionar()
    assert [x.z for x in j.linhas()] == [2.0, 4.5]
    assert j.linhas()[0] == ct.LinhaTirante(z=2.0)
    assert j.barra.botao_aplicar.isEnabled()
    e = j.campos[1]["z"].editor
    e.setText("9")
    e.textEdited.emit("9")
    assert "profundidade" in j.erros.text() and not j.barra.botao_aplicar.isEnabled()
    j.campos[1]["carater"].setCurrentText("Permanente")
    j.remover(1)
    assert len(j.linhas()) == 1 and j.erros.text() == ""


from tests.test_lancamento import janela_planta  # noqa: E402,F401  (fixture: Tipo do exemplo)


def test_painel_da_cortina_tirantes_com_desfazer(janela_planta, monkeypatch):
    from estructo.modelo import comandos as cmd
    from estructo_ui.janelas import elementos as jel
    from estructo_ui.janelas import tirantes_cortina as jtc
    janela, _planta, ed, tipo = janela_planta
    c1 = ct.CortinaEstacas(nome="CE1", pontos=[(30.0, 40.0), (40.0, 40.0)], altura_escavacao=8.0)
    assert janela._executar_dominio(cmd.criar(ed, c1, tipo.id))
    janela._ao_clicar_no_3d(c1.id, False)
    assert janela.inspector.objetos[0].get("resumo_tirantes") == "Nenhuma (em balanço)"
    botao = janela.inspector.findChild(object, f"acao_resumo_tirantes_{jel.ACAO_TIRANTES_CORTINA}")
    assert botao is not None and botao.text() == "Tirantes…"

    def exec_falso(dialogo):
        dialogo.adicionar()
        dialogo.adicionar()
        return 1
    monkeypatch.setattr(jtc.JanelaTirantesCortina, "exec", exec_falso)
    n = janela.pilha_desfazer.count()
    botao.click()
    assert [x.z for x in tipo.cortinas[0].linhas_tirante] == [2.0, 4.5]
    assert janela.pilha_desfazer.count() == n + 1
    assert janela.inspector.objetos[0].get("resumo_tirantes") == "2 linhas (z = 2,00; 4,50 m)"
    janela.pilha_desfazer.undo()
    assert tipo.cortinas[0].linhas_tirante == []


# --- desenho (P.6h8c, D-687) ----------------------------------------------------------------------------------------
def _corte(**k):
    from estructo.aplicacoes import cortina_desenho as cd
    proj, ed, c = _caso(**k)
    r = dc.dimensionar_cortina(ed, c, proj)
    assert r.erro is None, r.erro
    d = cd.dados_do_trecho(c, r.trechos[0], r.projeto_app["segments"][0], 0.0)
    return d, cd.documento_corte(d, "CE1")


def _textos_doc(doc):
    return [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and getattr(o.anotacao, "texto", None)]


def test_dados_das_linhas_no_trecho():
    """Trecho de 6,00 m, s_t 2,50: n = ⌈6/2,5⌉ = 3 tirantes a 6/3 = 2,00 m (item 8.47i do app); a 2,00 e 5,00 m, abaixo
    da viga (h 0,75): longarina b = D = 0,60, h = 0,60 (padrão do app)."""
    d, _doc = _corte()
    assert [(x["linha"], x["z"], x["n"], x["espacamento"]) for x in d["tirantes"]] == [(1, 2.0, 3, 2.0), (2, 5.0, 3, 2.0)]
    assert d["tirantes"][0]["longarina"] == dict(b=0.60, h=0.60)
    assert d["tirantes"][0]["P0"] == 200.0 and d["tirantes"][0]["carater"] == "provisoria"


def test_corte_com_tirantes_interrompidos_e_cotas_reais():
    """200 kN = 20,4 tf; livre 800 e bulbo 600 cm nas cotas alinhadas (comprimentos reais, o desenho é interrompido);
    profundidades encadeadas do topo: 200 e 300 cm."""
    d, doc = _corte()
    tx = _textos_doc(doc)
    assert "T1: 3 TIRANTES c/200 INCL. 15°" in tx and "T2: 3 TIRANTES c/200 INCL. 15°" in tx
    assert tx.count("P0=20,4 tf (PROVISÓRIO)") == 2 and tx.count("BULBO ø15") == 2
    assert tx.count("800") >= 2 and tx.count("600") >= 2
    assert "200" in tx and "300" in tx
    # o texto girado na inclinação do tirante (GEO5)
    giro = [o.anotacao.angulo for o in doc.objetos if o.anotacao is not None
            and (o.anotacao.texto or "").startswith("T1:")]
    assert len(giro) == 1 and giro[0] == pytest.approx(-math.radians(15.0))


def test_corte_sem_tirantes_nao_muda():
    d, doc = _corte(linhas=())
    assert d["tirantes"] == []
    assert not any("TIRANTES" in t for t in _textos_doc(doc))


# --- cabeça do tirante e detalhe típico ampliado (P.6h8c, referência do Eng. Rodrigo de 28/11/2026) ------------------
ROTULOS = ("CABEÇA DO TIRANTE", "PLACA DE APOIO", "BLOCO DE APOIO (CUNHA)", "PORCA / ANCORAGEM",
           "TRECHO NECESSÁRIO PARA PROTENSÃO", "ESTRUTURA DE CONTENÇÃO", "TUBO DE PROTEÇÃO DA CABEÇA", "TRECHO LIVRE")


def test_cabeca_cunha_e_placa_na_geometria_da_referencia():
    """Tirante a 15° abaixo da horizontal saindo da face x = 0: a cunha tem a face de trás vertical, encostada na
    estrutura (x = 0), e a da frente perpendicular ao tirante (produto escalar com u nulo); a placa encosta na cunha e
    tem as faces perpendiculares ao tirante; porca e protensão vêm antes da placa (s < 0)."""
    from estructo.aplicacoes import cortina_desenho as cd
    from estructo.aplicacoes import sapata_desenho as sd
    al = math.radians(15.0)
    u = (math.cos(al), -math.sin(al))
    cab = cd._cabeca(sd._Folha(10), (0.0, 0.0), u, 0.8 / u[0], ampliado=True)
    q = cab["cunha"]
    assert q[0][0] == pytest.approx(0.0) and q[3][0] == pytest.approx(0.0)
    frente = (q[2][0] - q[1][0], q[2][1] - q[1][1])
    assert frente[0] * u[0] + frente[1] * u[1] == pytest.approx(0.0, abs=1e-12)
    pl = cab["placa"]
    face = (pl[3][0] - pl[0][0], pl[3][1] - pl[0][1])
    assert face[0] * u[0] + face[1] * u[1] == pytest.approx(0.0, abs=1e-12)
    # a placa encosta na face da frente da cunha (o ponto do eixo dela, s = −e)
    assert cab["P"](-cab["e"], 0.0)[0] == pytest.approx((q[1][0] + q[2][0]) / 2, abs=1e-9)
    assert cab["s_protensao"] < cab["s_porca"] < -cab["e"] < 0.0
    assert cab["s_porca"] - cab["s_protensao"] == pytest.approx(cd.PROTENSAO)


def test_detalhe_tipico_da_cabeca():
    """O detalhe 1:10 tem todas as chamadas da referência, a perfuração pelo Ø do bulbo (0,15 m → ø15), o trecho de
    protensão cotado «VAR.» (o executor define) e nenhuma chamada cruza outra."""
    from estructo.aplicacoes import cortina_desenho as cd
    from estructo.aplicacoes.sapata_desenho import N_COTA
    d, _doc = _corte()
    cab = cd.documento_cabeca(d)
    assert cab.escala == 10
    tx = _textos_doc(cab)
    for r in ROTULOS:
        assert r in tx, r
    assert "PERFURAÇÃO ø15" in tx and "VAR." in tx
    chamadas = [o.primitiva.pontos for o in cab.objetos if o.nivel == N_COTA and o.primitiva is not None
                and o.primitiva.tipo == "Polilinha" and len(o.primitiva.pontos) == 3]
    assert len(chamadas) == len(ROTULOS) + 1
    for i, a in enumerate(chamadas):
        for b in chamadas[i + 1:]:
            for p, q in zip(a, a[1:]):
                for r, s in zip(b, b[1:]):
                    assert not cd._cruza(p, q, r, s)


def test_folha_tem_o_detalhe_da_cabeca_so_com_tirantes():
    from estructo.aplicacoes import cortina_desenho as cd
    d, _doc = _corte()
    tx = _textos_doc(cd.documento_corte_e_estacas(d, "CE1"))
    assert "DETALHE TÍPICO DA CABEÇA DO TIRANTE" in tx and "TUBO DE PROTEÇÃO DA CABEÇA" in tx
    d0, _ = _corte(linhas=())
    assert cd.documento_cabeca(d0) is None
    assert "DETALHE TÍPICO DA CABEÇA DO TIRANTE" not in _textos_doc(cd.documento_corte_e_estacas(d0, "CE1"))


@pytest.mark.parametrize("com_lajes", [False, True])
def test_previa_das_fases_e_a_do_calculo(com_lajes):
    """Prévia da janela de tirantes (decisão do Eng. Rodrigo de 28/11/2026): os nomes são os das fases que o cálculo
    manda ao motor (C11 sem lajes; C12 com as lajes, D-688), e os apoios são os de cada fase, lidos do projeto do app."""
    proj, ed, c = _caso_com_lajes() if com_lajes else _caso()
    r = dc.dimensionar_cortina(ed, c, proj)
    assert r.erro is None, r.erro
    fases = r.projeto_app["segments"][0]["cortina"]["fases"]
    previa = dc.fases_previstas(ed, c, proj)
    assert [p.split(" — ")[0] for p in previa] == [f["nome"] for f in fases]
    assert previa[0] == "1: escavação até 2,50 m — em balanço"
    if com_lajes:
        assert previa[-1] == "Travada pelas lajes — laje a 0,00 m, laje a 3,00 m, laje a 6,00 m, T2"
    else:
        assert previa[-1] == "Final — T1, T2"


def test_previa_das_fases_na_janela(qtbot):
    from estructo_ui.janelas.tirantes_cortina import JanelaTirantesCortina
    proj, ed, c = _caso(linhas=((2.0,),))
    j = JanelaTirantesCortina(c, edificio=ed, projeto=proj)
    qtbot.addWidget(j)
    itens = [j.fases.item(i).text() for i in range(j.fases.count())]
    assert itens == dc.fases_previstas(ed, c, proj)
    j.adicionar()
    itens2 = [j.fases.item(i).text() for i in range(j.fases.count())]
    assert len(itens2) > len(itens) and itens2 == dc.fases_previstas(ed, c, proj, j.linhas())
    while j.campos:
        j.remover(0)
    assert "balanço" in j.fases.item(0).text()
