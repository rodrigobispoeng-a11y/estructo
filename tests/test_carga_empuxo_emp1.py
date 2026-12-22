"""EMP.1 (D-2274, frente «efeitos × TQS», 13/12/2026): carga de empuxo solta, como a do Modelador do TQS.

Oráculos à mão: a carga do TQS é uma linha na planta do topo com a planta da base e as pressões na base e no topo
(tf/m², parte permanente no SetMainLoad e acidental no SetLiveLoad do caso EMPU); 1 tf/m² = 9,80665 kN/m² (D-17).
"""
import json
import sys
from pathlib import Path

import pytest

from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.modelo.arquivo_provisorio import de_dicionario, para_texto
from estructo.tqs import ida
from estructo.tqs import volta as vt

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "tqs_ponte"))
import montar_no_tqs as mt  # noqa: E402

TF = 9.80665


def _edificio(com_pilar: bool = True) -> Edificio:
    ed = Edificio("EMP", "Residencial", pavimentos=[Pavimento("Fundação", -3.0, 1.0, "Fundação"),
                                                    Pavimento("Subsolo", 0.0, 3.0, "Subsolo")])
    sub = ed.pavimentos[1]
    if com_pilar:
        for nome, x in (("P1", 0.0), ("P2", 4.0)):
            ed.pilares.append(el.Pilar(nome, x=x, y=0.0, insercao="Centro", nasce_pavimento_id=ed.pavimentos[0].id,
                                       morre_pavimento_id=sub.id, lances=[el.LancePilar(sub.id, 0.20, 0.20)]))
    sub.cargas_empuxo.append(el.CargaEmpuxo([(0.0, 0.0), (4.0, 0.0)], ed.pavimentos[0].id,
                                            g_base=2.0 * TF, g_topo=0.5 * TF, q_base=0.4 * TF, q_topo=0.4 * TF,
                                            nome="EMP1"))
    return ed


def _cotas(ed):
    return {p.id: p.cota for p in ed.pavimentos}


def test_validacao_aceita_a_carga_certa_e_recusa_base_acima_e_pressao_negativa():
    ed = _edificio()
    c = ed.pavimentos[1].cargas_empuxo[0]
    assert el.validar_carga_empuxo(c, ed.pavimentos[0].id, _cotas(ed), 0.0) == []
    ruim = el.CargaEmpuxo([(0.0, 0.0), (0.0, 0.0)], ed.pavimentos[1].id, g_base=-1.0)
    erros = el.validar_carga_empuxo(ruim, ed.pavimentos[1].id, _cotas(ed), 0.0)
    assert len(erros) >= 3            # pontos iguais, base que não está abaixo, pressão negativa


def test_carga_de_empuxo_ida_e_volta_no_arquivo():
    ed = _edificio()
    pr = Projeto(edificios=[ed])
    lido = de_dicionario(json.loads(para_texto(pr)))
    (c,) = lido.edificios[0].pavimentos[1].cargas_empuxo
    assert c.pontos == [(0.0, 0.0), (4.0, 0.0)]
    assert (c.g_base, c.g_topo, c.q_base, c.q_topo) == pytest.approx((2 * TF, 0.5 * TF, 0.4 * TF, 0.4 * TF))
    assert c.pavimento_base_id == lido.edificios[0].pavimentos[0].id and c.nome == "EMP1" and c.caso == 1


def test_ida_leva_a_carga_solta_com_g_e_q_em_tf_m2_no_caso_empu():
    ed = _edificio()
    pac = json.loads(json.dumps(ida.pacote(ed, Projeto(edificios=[ed]))))
    (e,) = next(p for p in pac["plantas"] if p["nome"] == "Subsolo")["empuxos"]
    assert e["pontos"] == [[0.0, 0.0], [400.0, 0.0]] and (e["base"], e["topo"]) == ("Fundação", "Subsolo")
    assert e["g"] == pytest.approx([2.0, 0.5]) and e["q"] == pytest.approx([0.4, 0.4])
    assert mt.tem_empuxo(pac)
    ops, avisos = mt.plano(pac)
    assert any(op[0] == "caso_empuxo" for op in ops)
    (op,) = [op for op in ops if op[0] == "empuxo"]
    assert op[1:6] == ("Subsolo", "Fundação", "EMP1", (0.0, 0.0), (400.0, 0.0))
    assert op[6] == pytest.approx((2.0, 0.5)) and op[7] == pytest.approx((0.4, 0.4))
    assert not any("nenhum pilar" in a for a in avisos)
    texto = mt.texto_do_plano(ops, avisos)
    assert "empuxo EMP1 de Fundação a Subsolo" in texto and "acidental 0.4 → 0.4" in texto


def test_ida_sem_pilar_perto_avisa_como_o_parfor_do_tqs():
    ed = _edificio(com_pilar=False)
    pac = json.loads(json.dumps(ida.pacote(ed, Projeto(edificios=[ed]))))
    _, avisos = mt.plano(pac)
    assert any("empuxo EMP1" in a and "nenhum pilar" in a for a in avisos)


def test_montador_grava_a_parte_acidental_no_set_live_load():
    valores = {}

    class Carga:
        def SetLoad(self, t):
            pass

        def SetMainLoad(self, k, v):
            valores[(id(self), "g", k)] = v

        def SetLiveLoad(self, k, v):
            valores[(id(self), "q", k)] = v

    class Atual:
        topLoad, baseLoad = Carga(), Carga()

    class Modelo:
        class current:
            class globalSoilpress:
                soilPressureLoad = Atual()

    class Planta:
        class create:
            @staticmethod
            def CreateSoilPressureLoad(*a):
                pass

    class M:
        LOADTYPE_DISARE = 0
    m = mt.Montador.__new__(mt.Montador)
    m.M, m.casos_grelha, m.caso_empuxo, m.log = M, (1, 5), 5, lambda _t: None
    m._empuxo(Modelo, Planta, ("empuxo", "Subsolo", "Fundação", "EMP1", (0.0, 0.0), (400.0, 0.0), (2.0, 0.5),
                               (0.4, 0.3)))
    base, topo = id(Atual.baseLoad), id(Atual.topLoad)
    assert valores[(base, "q", 5)] == 0.4 and valores[(topo, "q", 5)] == 0.3
    assert valores[(base, "q", 1)] == 0.0 and valores[(base, "g", 5)] == 2.0


def test_volta_do_ldf_cria_a_carga_de_empuxo_na_planta_do_topo():
    ed = _edificio()
    ed.pavimentos[1].cargas_empuxo.clear()
    avisos = []
    vt._empuxos(ed, [{"planta": "Subsolo", "inicio": [0.0, 500.0], "fim": [400.0, 500.0], "topo": "Subsolo",
                      "base": "Fundação", "valores": [1.0 * TF, 0.5 * TF], "caso": 1}], avisos, criar=True)
    (c,) = ed.pavimentos[1].cargas_empuxo
    assert c.pontos == [(0.0, 5.0), (4.0, 5.0)] and c.pavimento_base_id == ed.pavimentos[0].id
    assert (c.g_base, c.g_topo) == pytest.approx((TF, 0.5 * TF)) and c.nome == "EMP1"
    assert not any("sem viga-cortina embaixo" in a for a in avisos)
    # a volta pela API (sem os valores) reconhece a mesma linha, nos dois sentidos, e não avisa
    avisos2 = []
    vt._empuxos(ed, [{"planta": "Subsolo", "inicio": [400.0, 500.0], "fim": [0.0, 500.0], "topo": "Subsolo",
                      "base": "Fundação"}], avisos2)
    assert len(ed.pavimentos[1].cargas_empuxo) == 1
    assert not any("sem viga-cortina embaixo" in a for a in avisos2)


def test_volta_sem_a_planta_da_base_fica_no_aviso():
    ed = _edificio()
    ed.pavimentos[1].cargas_empuxo.clear()
    avisos = []
    vt._empuxos(ed, [{"planta": "Subsolo", "inicio": [0.0, 500.0], "fim": [400.0, 500.0], "topo": "Subsolo",
                      "base": "Inexistente", "valores": [1.0, 0.5]}], avisos, criar=True)
    assert not ed.pavimentos[1].cargas_empuxo
    assert sum("sem viga-cortina embaixo" in a for a in avisos) == 1


def test_rotulo_da_planta_empilha_topo_e_base_em_tf_m2():
    from estructo.desenho import cargas_planta as cp
    c = _edificio().pavimentos[1].cargas_empuxo[0]
    assert cp.linhas_empuxo(c) == ("EMP1", ["TOPO 0.500/0.400 tf/m2", "BASE 2.000/0.400 tf/m2"])


def test_portico_leva_a_carga_de_empuxo_aos_pilares_emp2():
    """EMP.2: o aviso provisório da EMP.1 saiu; a carga entra no pórtico no caso «Empuxo» (permanente)."""
    from estructo.analitico import cargas as cg
    from estructo.analitico import portico
    from test_cargas_k4a import _caso, _pilares
    proj, ed, tipo, _laje = _caso()
    _pilares(ed)
    p = cg.carregar_portico(proj, ed, portico.gerar(proj, ed))
    assert "Empuxo" not in {k.id for k in p.casos}
    tipo.cargas_empuxo.append(el.CargaEmpuxo([(0.0, 0.0), (4.0, 0.0)], ed.pavimentos[0].id, g_base=10.0))
    p = cg.carregar_portico(proj, ed, portico.gerar(proj, ed))
    assert not [d for d in p.diagnosticos if d.codigo == "EMP-REPARTICAO"]
    assert ("Empuxo", "permanente") in {(k.id, k.tipo) for k in p.casos}
    assert [c for c in p.cargas_concentradas if c.caso == "Empuxo"]


def test_planta_desenha_a_linha_com_tiques_e_o_rotulo(qtbot):
    from PySide6.QtWidgets import QGraphicsSimpleTextItem
    from estructo_ui.planta import vista as vp
    ed = _edificio()
    sub = ed.pavimentos[1]
    planta = vp.VistaPlanta()
    qtbot.addWidget(planta)
    planta.carregar(ed, sub.id)
    (item,) = [i for i in planta.cena.items() if i.data(1) == "carga_empuxo"]
    assert item.data(4) == sub.cargas_empuxo[0].id
    textos = [i.text() for i in item.childItems() if isinstance(i, QGraphicsSimpleTextItem)]
    textos_itens = [i for i in item.childItems() if isinstance(i, QGraphicsSimpleTextItem)]
    assert textos == ["EMP1", "TOPO 0.500/0.400 tf/m2", "BASE 2.000/0.400 tf/m2"]
    # TOPO e BASE alinhados à esquerda (linha horizontal: mesmo x de início), TOPO acima
    _nome, topo, base = textos_itens
    assert topo.pos().x() == pytest.approx(base.pos().x(), abs=1e-9)
    assert topo.mapToScene(0, 0).y() != pytest.approx(base.mapToScene(0, 0).y())


def _edificio_subsolos():
    ed = Edificio("EMP3", "Residencial", pavimentos=[Pavimento("Fundação", -6.0, 1.0, "Fundação"),
                                                     Pavimento("Subsolo 2", -3.0, 3.0, "Subsolo"),
                                                     Pavimento("Subsolo 1", 0.0, 3.0, "Subsolo"),
                                                     Pavimento("Térreo", 3.0, 3.0, "Térreo"),
                                                     Pavimento("Tipo", 6.0, 3.0, "Tipo", repeticoes=4),
                                                     Pavimento("Cobertura", 18.0, 3.0, "Cobertura")])
    return ed


def test_janela_le_tf_e_escolhe_a_base_pelo_clique_no_corte(qtbot):
    """Oráculo: 1,5 tf/m² = 1,5 × 9,80665 = 14,709975 kN/m²; a base só pode ser planta abaixo do topo."""
    from estructo_ui.janelas.empuxo import JanelaEmpuxo
    ed = _edificio_subsolos()
    fund, sub2, sub1, terreo = ed.pavimentos[:4]
    carga = el.CargaEmpuxo([(0.0, 0.0), (4.0, 0.0)], sub1.id, nome="EMP1")
    j = JanelaEmpuxo(carga, ed, terreo.id, "TQS")
    qtbot.addWidget(j)
    assert [j.base.itemData(k) for k in range(j.base.count())] == [sub1.id, sub2.id, fund.id]
    assert not j.barra.botao_aplicar.isEnabled()                   # pressões nulas
    j.campos["g_base"].setText("1,5")
    j.campos["q_topo"].setText("0,2")
    assert j.barra.botao_aplicar.isEnabled()
    j.clicar_nivel(fund.id)
    j.clicar_nivel(terreo.id)                                      # o topo não serve de base: não muda
    c = j.carga()
    assert c.pavimento_base_id == fund.id and c.g_base == pytest.approx(1.5 * TF, rel=1e-12)
    assert c.q_topo == pytest.approx(0.2 * TF, rel=1e-12) and c.g_topo == 0.0 and c.id == carga.id
    j.resize(900, 600)
    j.show()
    poli = j.esquema.trapezio()
    assert poli is not None and poli[0].y() > poli[2].y()          # base embaixo, topo em cima
    assert poli[1].x() < poli[0].x()                                # do lado de fora da face (no solo)
    assert not j.esquema.geometria().com_nomes                      # sem a coluna com o nome das plantas
    assert j.esquema.rotulos[0].startswith("BASE Fundação") and j.esquema.rotulos[1].startswith("TOPO Térreo")
    j.campos["g_base"].setText("-1")
    assert not j.barra.botao_aplicar.isEnabled()


def test_janela_sem_mudar_o_texto_guarda_o_valor_interno_exato():
    from estructo_ui.janelas.empuxo import JanelaEmpuxo
    ed = _edificio_subsolos()
    carga = el.CargaEmpuxo([(0.0, 0.0), (4.0, 0.0)], ed.pavimentos[2].id, g_base=12.3456789)
    j = JanelaEmpuxo(carga, ed, ed.pavimentos[3].id, "TQS")
    assert j.carga().g_base == 12.3456789


def test_comando_cria_e_edita_pela_janela_com_desfazer(qtbot):
    from estructo.modelo import Obra
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.planta import vista as vp
    ed = _edificio_subsolos()
    terreo = ed.pavimentos[3]
    jp = JanelaPrincipal()
    qtbot.addWidget(jp)
    jp.definir_projeto(Projeto(obra=Obra("X", autores=["A"]), edificios=[ed]))
    planta = vp.VistaPlanta()
    qtbot.addWidget(planta)
    planta.carregar(ed, terreo.id)
    perguntas = []

    def responder(carga, topo_id, titulo="Carga de empuxo"):
        perguntas.append((carga.nome, carga.pavimento_base_id, topo_id, titulo))
        carga.g_base = 20.0
        return carga
    jp.perguntar_empuxo = responder
    assert jp.criar_empuxo(planta, (0.0, 0.0), (4.0, 0.0))
    e = jp._edificio_de_trabalho()
    pav = next(p for p in e.pavimentos if p.id == terreo.id)
    (c,) = pav.cargas_empuxo
    # a base sugerida é a planta logo abaixo do topo
    assert perguntas[0][:3] == ("EMP1", ed.pavimentos[2].id, terreo.id) and c.g_base == 20.0
    assert jp.criar_empuxo(planta, (0.0, 5.0), (4.0, 5.0))
    assert [x.nome for x in pav.cargas_empuxo] == ["EMP1", "EMP2"]

    def mudar(carga, topo_id, titulo=""):
        perguntas.append(titulo)
        from dataclasses import replace
        return replace(carga, pavimento_base_id=ed.pavimentos[0].id)
    jp.perguntar_empuxo = mudar
    assert jp.editar_empuxo(c.id)
    assert perguntas[-1] == "Carga de empuxo EMP1"
    pav = next(p for p in jp._edificio_de_trabalho().pavimentos if p.id == terreo.id)
    assert pav.cargas_empuxo[0].pavimento_base_id == ed.pavimentos[0].id
    jp.pilha_desfazer.undo()
    pav = next(p for p in jp._edificio_de_trabalho().pavimentos if p.id == terreo.id)
    assert pav.cargas_empuxo[0].pavimento_base_id == ed.pavimentos[2].id
