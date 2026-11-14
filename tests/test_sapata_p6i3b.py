"""P.6i3b: edição da sapata lançada (dois cliques e inspector) e da viga alavanca.

Caso de referência (o do P.6i3a): pilar P1 40 × 40 em (5, 2), nascendo na Fundação. Oráculos à mão:
- isolada com aba 0,40: base de −0,60 a 0,60 nos dois eixos, B = L = 1,20, modo "aba";
- de divisa à direita com aba 0,30: u de −0,20 − 0,30 = −0,50 a 0,20 (aba zero à direita), v de −0,50 a 0,50:
  B = 0,70, L = 1,00, lado "Direita", modo "aba" com 0,30;
- B × L = 2,00 × 3,00: abas 0,80 em x e 1,30 em y, diferentes: modo "dimensões"; 2,00 × 2,00 dá abas iguais (0,80) e
  volta como "aba" 0,80, a mesma base;
- girada à mão de 0,3 rad com o pilar sem girar: no sistema da sapata, a meia caixa do pilar é
  0,2·(cos 0,3 + sen 0,3) = 0,2·(0,955336 + 0,295520) = 0,250171; com aba 0,40 a base vai a ±0,650171, e a origem e o
  ângulo ficam.
"""
import math

import pytest
from PySide6.QtWidgets import QDialog

from estructo.modelo import comandos as cm
from estructo.modelo import sapatas as sp

from test_sapata_p6i3a import _caso


def _p(c):
    return [float(x) for q in c for x in q]


def _isolada(aba=0.40, tipo="Isolada", lado="Esquerda", dims=None):
    ed, fund, s0 = _caso()
    fund.sapatas.remove(s0)
    s = sp.sapata_sob_pilares(ed, fund.id, ["P1"], tipo, aba=None if dims else aba, dimensoes=dims, lado_divisa=lado,
                              altura=0.60, altura_borda=0.25, nome="S1")
    fund.sapatas.append(s)
    return ed, fund, s


def test_parametros_da_isolada_por_aba():
    ed, fund, s = _isolada()
    v = sp.parametros_da_sapata(ed, fund.id, s)
    assert v["modo"] == "aba" and v["aba"] == pytest.approx(0.40)
    assert (v["b"], v["l"]) == pytest.approx((1.20, 1.20))
    assert (v["altura"], v["altura_borda"], v["folga"]) == pytest.approx((0.60, 0.25, 0.05))


def test_parametros_da_divisa():
    ed, fund, s = _isolada(0.30, "Divisa", "Direita")
    v = sp.parametros_da_sapata(ed, fund.id, s)
    assert v["tipo"] == "Divisa" and v["lado_divisa"] == "Direita"
    assert v["modo"] == "aba" and v["aba"] == pytest.approx(0.30)
    assert (v["b"], v["l"]) == pytest.approx((0.70, 1.00))


@pytest.mark.parametrize("dims, modo", [((2.0, 3.0), "dimensoes"), ((2.0, 2.0), "aba")])
def test_parametros_por_dimensoes(dims, modo):
    ed, fund, s = _isolada(dims=dims)
    v = sp.parametros_da_sapata(ed, fund.id, s)
    assert v["modo"] == modo and (v["b"], v["l"]) == pytest.approx(dims)
    if modo == "aba":
        assert v["aba"] == pytest.approx(0.80)


def test_ida_e_volta_reproduz_a_base():
    for args in ((0.40,), (0.30, "Divisa", "Direita"), (0.25, "Divisa", "Abaixo"), (0.4, "Isolada", "Esquerda",
                                                                                   (2.0, 3.0))):
        ed, fund, s = _isolada(*args)
        campos = sp.campos_redimensionados(ed, fund.id, s, sp.parametros_da_sapata(ed, fund.id, s))
        assert _p(campos["contorno"]) == pytest.approx(_p(s.contorno))


def test_redimensionar_por_comando_com_desfazer():
    ed, fund, s = _isolada()
    v = sp.parametros_da_sapata(ed, fund.id, s) | {"modo": "dimensoes", "b": 1.50, "l": 2.00, "altura": 0.70,
                                                   "folga": 0.10}
    dif = cm.alterar(ed, s.id, **sp.campos_redimensionados(ed, fund.id, s, v))
    cm.aplicar(ed, dif)
    novo = fund.sapatas[0]
    assert _p(novo.contorno) == pytest.approx(_p([(-0.75, -1.0), (0.75, -1.0), (0.75, 1.0), (-0.75, 1.0)]))
    assert (novo.altura, novo.folga) == pytest.approx((0.70, 0.10))
    cm.aplicar(ed, dif.inversa())
    assert _p(fund.sapatas[0].contorno) == pytest.approx(_p([(-0.6, -0.6), (0.6, -0.6), (0.6, 0.6), (-0.6, 0.6)]))


def test_sapata_girada_a_mao_mantem_origem_e_angulo():
    ed, fund, s = _isolada()
    s.angulo = 0.3
    origem = s.origem
    campos = sp.campos_redimensionados(ed, fund.id, s, sp.parametros_da_sapata(ed, fund.id, s) | {"aba": 0.40,
                                                                                                    "modo": "aba"})
    meia = 0.2 * (math.cos(0.3) + math.sin(0.3)) + 0.40
    assert meia == pytest.approx(0.650171, abs=1e-6)
    assert _p(campos["contorno"]) == pytest.approx(_p([(-meia, -meia), (meia, -meia), (meia, meia), (-meia, meia)]))
    assert "origem" not in campos and "angulo" not in campos and s.origem == origem


@pytest.mark.parametrize("mudanca, motivo", [({"tipo": "Associada"}, "dois pilares"),
                                             ({"altura_borda": 0.80}, "h0"),
                                             ({"folga": -0.01}, "folga"),
                                             ({"modo": "dimensoes", "b": 0.30, "l": 1.0}, "não cobre")])
def test_redimensionar_recusa(mudanca, motivo):
    ed, fund, s = _isolada()
    with pytest.raises(ValueError, match=motivo):
        sp.campos_redimensionados(ed, fund.id, s, sp.parametros_da_sapata(ed, fund.id, s) | mudanca)


def test_sapata_sem_pilar_nao_edita():
    ed, fund, s = _isolada()
    s.pilares = []
    with pytest.raises(ValueError, match="não tem pilar"):
        sp.parametros_da_sapata(ed, fund.id, s)


# --- tela ----------------------------------------------------------------------------------------------------------
@pytest.fixture
def janela(qtbot):
    from estructo.modelo import Projeto
    from estructo_ui.janela_principal import JanelaPrincipal
    ed, fund, s = _isolada()
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(Projeto(edificios=[ed]))
    j._edificio_de_trabalho = lambda: ed
    return j, ed, fund, s


def test_dois_cliques_abrem_a_janela_preenchida_e_aplicam(janela):
    j, ed, fund, s = janela
    vistos = {}

    def aceitar(dialogo):
        vistos.update(dialogo.valores())
        vistos["titulo"] = dialogo.windowTitle()
        dialogo.aba.setValue(0.50)
        dialogo.h1.setValue(0.80)
        dialogo.folga.setValue(0.10)
        return True

    assert j.editar_sapata(s.id, aceitar)
    assert vistos["aba"] == pytest.approx(0.40) and vistos["modo"] == "aba" and "S1" in vistos["titulo"]
    assert vistos["folga"] == pytest.approx(0.05)
    novo = fund.sapatas[0]
    assert novo.id == s.id and novo.contorno[0] == pytest.approx((-0.70, -0.70))
    assert (novo.altura, novo.folga) == pytest.approx((0.80, 0.10))
    j.pilha_desfazer.undo()
    assert fund.sapatas[0].contorno[0] == pytest.approx((-0.60, -0.60))


def test_dois_cliques_na_viga_alavanca(janela):
    j, ed, fund, s = janela
    s2 = sp.sapata_sob_pilares(ed, fund.id, ["P2"], "Isolada", nome="S2")
    fund.sapatas.append(s2)
    fund.sapatas[0].tipo = "Divisa"
    va = sp.viga_alavanca_entre(ed, fund, s.id, s2.id, 0.25, 0.60, "VA1")
    fund.vigas_alavanca.append(va)

    def aceitar(dialogo):
        assert (dialogo.b.value(), dialogo.h.value()) == pytest.approx((0.25, 0.60))
        dialogo.h.setValue(0.80)
        return True

    assert j.editar_viga_alavanca(va.id, aceitar)
    assert fund.vigas_alavanca[0].h == pytest.approx(0.80)


def test_cancelar_nao_muda(janela):
    j, ed, fund, s = janela
    assert not j.editar_sapata(s.id, lambda d: False)
    assert fund.sapatas[0].contorno[0] == pytest.approx((-0.60, -0.60))
    assert QDialog  # a janela é um QDialog (exec no uso real)


def test_inspector_mostra_e_altera_pelo_dominio(janela):
    from estructo_ui.janelas import elementos as jel
    j, ed, fund, s = janela
    a = jel.AtributosSapata(s, fund, ed)
    assert a.get("b") == pytest.approx(1.20) and a.get("pilares") == "P1"
    assert a.get("volume") == "0,627 m³"            # 1,2·1,2·0,25 + 0,35/3·(1,44 + 0,25 + 0,6) = 0,360 + 0,267167
    campos = a.campos_do_dominio({"b": 1.50})
    assert _p(campos["contorno"]) == pytest.approx(_p([(-0.75, -0.6), (0.75, -0.6), (0.75, 0.6), (-0.75, 0.6)]))
    j._aplicar_pelo_dominio([a], {"b": 1.50, "nome": "S9"})
    assert fund.sapatas[0].nome == "S9" and fund.sapatas[0].contorno[1] == pytest.approx((0.75, -0.6))


def test_selecao_mostra_sapata_e_viga_alavanca_no_painel(janela):
    j, ed, fund, s = janela
    s2 = sp.sapata_sob_pilares(ed, fund.id, ["P2"], "Isolada", nome="S2")
    fund.sapatas.append(s2)
    fund.sapatas[0].tipo = "Divisa"
    va = sp.viga_alavanca_entre(ed, fund, s.id, s2.id, 0.25, 0.60, "VA1")
    fund.vigas_alavanca.append(va)
    j._fora_da_arvore = {s.id}
    j._mostrar_fora_da_arvore()
    assert j.inspector.descricao.tipo == "Sapata" and j.inspector.titulo.text() == "S1"
    j._fora_da_arvore = {va.id}
    j._mostrar_fora_da_arvore()
    assert j.inspector.descricao.tipo == "Viga alavanca"
    assert j.inspector.objetos[0].get("ligacao") == "S1 → S2"
    assert j.inspector.objetos[0].get("comprimento") == "5,00 m"      # P1 (5; 2) a P2 (10; 2)


def test_chanfro_com_a_caneta_do_contorno():
    """O chanfro da sapata não usa a caneta das estacas do bloco (tracejada): a figura marca as arestas como
    contínuas, e o DXF as põe na parte "contorno"."""
    from estructo import planta as pl
    from estructo_ui.planta.exportar_dxf import PARTE_DO_PAPEL
    ed, fund, s = _isolada()
    (fig,) = [f for f in pl.figuras_da_planta(ed, fund.id) if f.elemento_id == s.id]
    assert fig.arestas and fig.arestas_continuas
    assert PARTE_DO_PAPEL["linhas_sapata"] == "contorno"


def test_bloco_continua_com_as_estacas_tracejadas():
    """Revisão P.6i3b: só a sapata tem as arestas contínuas; as do bloco são as estacas (parte "estacas")."""
    from estructo import planta as pl
    from estructo.fundacoes.blocos import arranjos as ar
    from estructo.modelo import blocos as bl
    from estructo_ui.planta.exportar_dxf import PARTE_DO_PAPEL
    ed, fund, s = _isolada()
    fund.sapatas.clear()
    b = bl.bloco_sob_pilares(ed, fund.id, ["P2"], ar.CATALOGO[4][0], 0.5, nome="B1")
    fund.blocos.append(b)
    (fig,) = [f for f in pl.figuras_da_planta(ed, fund.id) if f.elemento_id == b.id]
    assert fig.arestas and fig.arestas_continuas is False
    assert PARTE_DO_PAPEL["linhas_bloco"] == "estacas"


@pytest.mark.parametrize("lado", ["Esquerda", "Direita", "Abaixo", "Acima"])
def test_ida_e_volta_da_divisa_em_dimensoes(lado):
    """Divisa 1,00 × 1,50 encostada no pilar 40 × 40: B ≠ L, então o modo volta "dimensões", com o mesmo lado."""
    ed, fund, s = _isolada(tipo="Divisa", lado=lado, dims=(1.00, 1.50))
    v = sp.parametros_da_sapata(ed, fund.id, s)
    assert v["modo"] == "dimensoes" and v["lado_divisa"] == lado and (v["b"], v["l"]) == pytest.approx((1.0, 1.5))
    assert _p(sp.campos_redimensionados(ed, fund.id, s, v)["contorno"]) == pytest.approx(_p(s.contorno))


def test_editar_associada():
    """Associada em P1 (5; 2) e P2 (10; 2), 40 × 40, aba 0,30: envoltória local u de −2,70 a 2,70 (centros a ±2,5),
    base u ±3,00, v ±0,50; com aba 0,50, u ±3,20 e v ±0,70; e não vira isolada (dois pilares)."""
    ed, fund, s0 = _caso()
    fund.sapatas.remove(s0)
    s = sp.sapata_sob_pilares(ed, fund.id, ["P1", "P2"], "Associada", aba=0.30, nome="S1")
    fund.sapatas.append(s)
    v = sp.parametros_da_sapata(ed, fund.id, s)
    assert v["modo"] == "aba" and v["aba"] == pytest.approx(0.30) and (v["b"], v["l"]) == pytest.approx((6.0, 1.0))
    c = sp.campos_redimensionados(ed, fund.id, s, v | {"aba": 0.50})["contorno"]
    assert _p(c) == pytest.approx(_p([(-3.2, -0.7), (3.2, -0.7), (3.2, 0.7), (-3.2, 0.7)]))
    with pytest.raises(ValueError, match="um pilar só"):
        sp.campos_redimensionados(ed, fund.id, s, v | {"tipo": "Isolada"})


def test_painel_so_altura_mantem_a_base_descentrada():
    """Revisão P.6i3b: base deslocada à mão 0,10 em x; mudar só h1 no painel não a recentra."""
    from estructo_ui.janelas import elementos as jel
    ed, fund, s = _isolada()
    s.contorno = [(u + 0.10, v) for u, v in s.contorno]
    campos = jel.AtributosSapata(s, fund, ed).campos_do_dominio({"altura": 0.80})
    assert "contorno" not in campos and campos["altura"] == pytest.approx(0.80)
