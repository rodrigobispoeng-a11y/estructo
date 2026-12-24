"""SE.6b1: tubulão no modelo e na tela.

Volume à mão, fuste 1,00 m, base 2,00 m, comprimento 6,00 m, base com 1,10 m e rodapé de 0,20 m:
- rodapé: π·2,00²/4·0,20 = 0,628319 m³; tronco: π/12·0,90·(4 + 2 + 1) = 1,649336 m³; fuste: π/4·(6,00 − 1,10) = 3,848451 m³; soma 6,126106 m³.
- β = atan(0,90/0,50) = 60,945°.
"""
import copy
import json
import math
from types import SimpleNamespace

import pytest

from estructo.modelo import AVISO, ERRO, validar
from estructo.modelo import comandos as cm
from estructo.modelo import elementos as el
from estructo.modelo import tubuloes as mt
from tests.test_lancamento import janela_planta  # noqa: F401  (fixture: Tipo do exemplo)
from tests.test_sapata_p6i2 import _caso, _na_fundacao

MEDIDAS = {"fuste": 1.00, "base": 2.00, "comprimento": 6.00, "altura_base": 1.10}
VOLUME = 6.126106


def _com_tubulao(ids=("P1",), **medidas):
    proj, ed, fund = _caso()
    t = mt.tubulao_sob_pilares(ed, fund.id, list(ids), nome="T1", **(MEDIDAS | medidas))
    cm.aplicar(ed, cm.criar(ed, t, fund.id))
    return proj, ed, fund, fund.tubuloes[0]


def _problemas(proj, severidade):
    return [p.mensagem for p in validar(proj) if p.severidade == severidade and "tubuloes" in p.caminho]


def test_sob_o_pilar_e_no_centro_de_dois():
    _p, _ed, _f, t = _com_tubulao()
    assert t.origem == pytest.approx((5.0, 2.0)) and t.pilares == ["P1"]
    _p, _ed, _f, t = _com_tubulao(("P1", "P2"))
    assert t.origem == pytest.approx((5.5, 2.0))


def test_altura_da_base_automatica():
    """(2,00 − 1,00)/2·tan 60° + 0,20 = 1,066 m → 1,10 m."""
    assert _com_tubulao(altura_base=None)[3].altura_base == pytest.approx(1.10)


@pytest.mark.parametrize("ids, medidas, trecho", [
    ([], {}, "escolha o pilar"),
    (["X"], {}, "inexistente"),
    (["P1"], {"base": 0.80}, "menor que o fuste"),
    (["P1"], {"comprimento": 1.0}, "deve passar"),
])
def test_recusas(ids, medidas, trecho):
    _p, ed, fund = _caso()
    with pytest.raises(ValueError, match=trecho):
        mt.tubulao_sob_pilares(ed, fund.id, ids, **(MEDIDAS | medidas))


def test_valido_e_avisos_da_norma():
    proj, _ed, _f, t = _com_tubulao()
    assert _problemas(proj, ERRO) == [] and _problemas(proj, AVISO) == []
    t.altura_base, t.fuste, t.comprimento = 0.60, 0.80, 15.5
    avisos = " ".join(_problemas(proj, AVISO))
    assert "8.2.3.6.1" in avisos and "18.7.2.17" in avisos and "18.7.2.16" in avisos
    t.escavacao = "Mecânica"
    assert "NR-18" not in " ".join(_problemas(proj, AVISO))
    t.fuste = 0.40
    assert "sai do fuste" in " ".join(_problemas(proj, AVISO))          # o canto do pilar de 20 × 50 fica a 0,27 m do eixo
    t.base = 0.30
    assert "não pode ser menor que o fuste" in " ".join(_problemas(proj, ERRO))


def test_um_pilar_numa_fundacao_so():
    from estructo.modelo import sapatas as sp
    proj, ed, fund, _t = _com_tubulao()
    fund.sapatas.append(sp.sapata_sob_pilares(ed, fund.id, ["P1"]))
    assert any("outra fundação" in m for m in _problemas(proj, ERRO))
    fund.sapatas.clear()
    assert sp.fundacao_do_pilar(fund, "P1") is fund.tubuloes[0] and sp.fundacao_do_pilar(fund, "P2") is None


def test_classe_do_concreto_pela_agressividade():
    """Tabela 4 da NBR 6122: C25 nas classes I e II, C40 nas III e IV."""
    proj, ed, _f, t = _com_tubulao()
    t.fck = 25.0
    assert _problemas(proj, AVISO) == []
    ed.caa = "III"
    assert "C40" in " ".join(_problemas(proj, AVISO))
    t.fck = 40.0
    assert _problemas(proj, AVISO) == []


def test_movido_para_longe_do_pilar_avisa():
    proj, ed, _f, t = _com_tubulao()
    cm.aplicar(ed, cm.mover(ed, [t.id], 7.0, 0.0))
    assert any("está fora do fuste" in m for m in _problemas(proj, AVISO))


def test_planta_de_cargas_uma_linha_no_eixo_do_fuste():
    """Dois pilares no tubulão, com 100 e 300 kN em x = 5,0 e 6,0 (eixo em 5,5): N = 400 kN e My = −0,5·100 + 0,5·300 = 100 kN·m."""
    from estructo.fundacoes import planta_cargas as pc
    _p, ed, _f, t = _com_tubulao(("P1", "P2"))
    p1, p2 = (next(p for p in ed.pilares if p.id == i) for i in ("P1", "P2"))
    assert pc.nome_do_elemento(ed, p1) == pc.nome_do_elemento(ed, p2) == "T1"
    x0, y0 = t.origem
    agrupar, _primeiros = pc.agrupador(ed, ["P1", "P2"], {"P1": (x0 - 0.5, y0), "P2": (x0 + 0.5, y0)})
    soma = agrupar({"P1": (0.0, 0.0, 100.0, 0.0, 0.0, 0.0), "P2": (0.0, 0.0, 300.0, 0.0, 0.0, 0.0)})
    assert soma == {"T1": pytest.approx((0.0, 0.0, 400.0, 0.0, 100.0, 0.0))}


def test_ponta_da_viga_no_fuste_liga_na_base_do_pilar():
    """D-1853: a ponta que cai no fuste, longe da seção do pilar, liga no nó da base dele por trecho rígido."""
    from estructo.analitico import portico
    proj, ed, fund, t = _com_tubulao(("P1",), fuste=1.60, base=2.40, altura_base=None)
    y = t.origem[1] + 0.60
    cm.aplicar(ed, cm.criar(ed, el.Viga("V90", b=0.20, h=0.50, pontos=[(t.origem[0], y), (t.origem[0] - 4.0, y)]), fund.id))

    def ligada():
        return any("ponta sobre a fundação do P1" in d.mensagem for d in portico.gerar(proj, ed).diagnosticos)
    assert ligada()
    fund.tubuloes.clear()
    assert not ligada()


def test_folha_e_corte():
    from estructo.desenho import cortes_edificio as ce
    from estructo.desenho.formas_entrega import _primeira_linha
    from estructo.modelo.emissao import TIPO_FUNDACAO
    _p, ed, fund, t = _com_tubulao()
    fund.tipo = TIPO_FUNDACAO
    assert _primeira_linha(ed, fund) == "PLANTA DE LOCAÇÃO DE TUBULÕES E PILARES"
    assert ce._nomes(ed)[t.id] == "T1"
    x, y = t.origem
    cortado = next(r for r in ce.geometria(ed, SimpleNamespace(a=(x - 3.0, y), b=(x + 3.0, y))).cortados if r.elemento_id == t.id)
    assert cortado.u1 - cortado.u0 == pytest.approx(1.00, abs=0.01) and (cortado.z0, cortado.z1) == pytest.approx((-1.9, 0.0))


def test_arquivo_ida_e_volta_e_hash_sem_tubulao():
    from estructo.modelo.arquivo_provisorio import de_dicionario, para_dicionario
    from estructo.modelo.revisoes import _sem_revisao, calcular_hash, conteudo
    proj, ed, _f, t = _com_tubulao(tensao_admissivel=400.0)
    volta = de_dicionario(json.loads(json.dumps(para_dicionario(proj))))
    assert volta.edificios[0].pavimentos[0].tubuloes == [t]
    com = calcular_hash(proj, ed)
    t.comprimento = 7.0
    assert calcular_hash(proj, ed) != com
    proj, ed, _f = _caso()
    assert "tubuloes" not in _sem_revisao(conteudo(proj, ed))["edificio"]["pavimentos"][0]


def test_comandos_mover_copiar_e_apagar_o_pilar():
    _p, ed, fund, t = _com_tubulao()
    antes = t.origem
    dif = cm.mover(ed, ["P1", t.id], 1.0, 0.5)
    cm.aplicar(ed, dif)
    assert fund.tubuloes[0].origem == pytest.approx((6.0, 2.5))
    cm.reverter(ed, dif)
    assert fund.tubuloes[0].origem == pytest.approx(antes)
    cm.aplicar(ed, cm.copiar(ed, [t.id], 3.0, 0.0))
    copia = next(x for x in fund.tubuloes if x.id != t.id)
    assert copia.origem == pytest.approx((8.0, 2.0)) and copia.pilares == [] and copia.nome != t.nome
    cm.aplicar(ed, cm.apagar(ed, ["P1"], propagar=True))
    assert next(x for x in fund.tubuloes if x.id == t.id).pilares == []


def test_comandos_girar_e_espelhar():
    _p, ed, fund, t = _com_tubulao()
    cm.aplicar(ed, cm.girar(ed, [t.id], (0.0, 0.0), math.pi / 2))
    assert fund.tubuloes[0].origem == pytest.approx((-2.0, 5.0)) and fund.tubuloes[0].angulo == pytest.approx(math.pi / 2)
    cm.aplicar(ed, cm.espelhar(ed, [t.id], (0.0, 0.0), (0.0, 1.0)))
    espelho = next((x for x in fund.tubuloes if x.id != t.id), fund.tubuloes[0])
    assert espelho.origem == pytest.approx((2.0, 5.0)) and math.sin(espelho.angulo) == pytest.approx(1.0)


def test_copia_do_edificio_troca_os_ids():
    _p, ed, _f, t = _com_tubulao()
    novo = copy.deepcopy(ed)
    el.religar_elementos(novo, {p.id: p.id for p in novo.pavimentos})
    copia = novo.pavimentos[0].tubuloes[0]
    assert copia.id != t.id and copia.pilares == [next(p.id for p in novo.pilares if p.nome == "P1")]


def test_solido_fechado_com_o_volume_exato():
    from estructo.geometria import solidos as so
    _p, ed, _f, t = _com_tubulao(desnivel_topo=0.50)
    s = so.solidos_do_elemento(ed, t.id)[0]
    assert s.tipo == "Tubulão" and (s.z0, s.z1) == pytest.approx((-6.50, -0.50)) and s.volume == pytest.approx(VOLUME, abs=1e-5)
    vert, v = s.vertices, 0.0
    for i, j, k in s.triangulos:
        a, b, c = vert[i], vert[j], vert[k]
        v += (a[0] * (b[1] * c[2] - b[2] * c[1]) - a[1] * (b[0] * c[2] - b[2] * c[0]) + a[2] * (b[0] * c[1] - b[1] * c[0])) / 6.0
    n = mt.LADOS_MALHA                                                  # o polígono inscrito tem menos área que o círculo
    assert v == pytest.approx(VOLUME * n / (2 * math.pi) * math.sin(2 * math.pi / n), rel=1e-6)
    lados = {}
    for tri in s.triangulos:                                             # fechada: cada lado aparece uma vez em cada sentido
        for a, b in zip(tri, tri[1:] + tri[:1]):
            lados[(a, b)] = lados.get((a, b), 0) + 1
    assert all(q == 1 and lados.get((b, a)) == 1 for (a, b), q in lados.items())


def test_figura_na_planta():
    from estructo import planta as pl
    _p, ed, fund, t = _com_tubulao()
    f = next(f for f in pl.figuras_da_planta(ed, fund.id) if f.elemento_id == t.id)
    assert f.titulo == "T1" and f.dimensao == "F=100 B=200" and f.dimensao_superior == "HB=110\nCA=0.00m/-6.00m"
    assert max(p[0] for p in f.contornos[0]) == pytest.approx(5.50, abs=0.01)
    assert max(p[0] for a in f.arestas for p in a) == pytest.approx(6.00, abs=0.01)


def test_catalogo_cria_e_recusa_pilar_ocupado():
    from estructo.aplicacao import catalogo as ca
    _p, ed, fund = _caso()
    dif = ca.criar_tubulao(ed, fund.id, ["P1"], fuste=100.0, base=200.0, comprimento=6.0)
    cm.aplicar(ed, dif)
    t = fund.tubuloes[0]
    assert (t.fuste, t.base, t.altura_base) == pytest.approx((1.0, 2.0, 1.10)) and t.nome == "T1"
    with pytest.raises(cm.ComandoRecusado, match="já tem tubulão"):
        ca.criar_sapata(ed, fund.id, ["P1"])


def test_fixar_a_cota_da_base():
    from estructo.modelo.comandos_modelador import fixar_cota_fundacao
    _p, ed, fund, t = _com_tubulao()
    cm.aplicar(ed, fixar_cota_fundacao(ed, [t.id], -7.0, "base"))
    assert fund.tubuloes[0].desnivel_topo == pytest.approx(1.0)


def test_ifc_como_fundacao_em_tubulao(tmp_path):
    import ifcopenshell

    from estructo.bim import exportar_ifc as ei
    proj, ed, _f, _t = _com_tubulao()
    destino = tmp_path / "t.ifc"
    ei.exportar_edificio(ed, destino, projeto=proj)
    peca = next(p for p in ifcopenshell.open(str(destino)).by_type("IfcFooting") if p.Name == "T1")
    assert peca.PredefinedType == "CAISSON_FOUNDATION"


# ------------------------------------------------------------------------------------------------ tela
def test_janela_calcula_a_altura_e_avisa(qtbot):
    from PySide6.QtWidgets import QDialogButtonBox

    from estructo_ui.tubuloes.lancamento import DialogoTubulao
    d = DialogoTubulao()
    qtbot.addWidget(d)
    d.fuste.setValue(1.00)
    d.base.setValue(2.00)
    assert d.valores()["altura_base"] == pytest.approx(1.10) and not d.altura_base.isEnabled()
    assert d.volume.text() == "6,13 m³" and "encamisamento" in d.avisos.text()
    d.escavacao.setCurrentText("Mecânica")
    assert d.avisos.text() == ""
    d.automatica.setChecked(False)
    d.altura_base.setValue(0.60)
    assert "60°" in d.avisos.text()
    d.base.setValue(0.80)
    assert not d.botoes.button(QDialogButtonBox.StandardButton.Ok).isEnabled()


def test_janela_guarda_as_medidas_que_ninguem_mudou(qtbot):
    from estructo_ui.tubuloes.lancamento import CAMPOS, DialogoTubulao
    medidas = dict(zip(CAMPOS, (0.905, 1.813, 70.0, 1.234, 0.20, 0.123, "Manual")))
    d = DialogoTubulao(medidas, editar="T1")
    qtbot.addWidget(d)
    assert d.valores() == medidas
    d.base.setValue(2.00)
    assert d.valores() == medidas | {"base": 2.00}


def test_lancar_editar_e_desfazer_pela_tela(janela_planta):  # noqa: F811
    janela, planta, ed, _tipo = janela_planta
    fund, pil = _na_fundacao(janela, ed)
    assert janela.registro.implementado("fundacoes.tubulao")
    livre = next(p for p in pil.values() if p.nasce_pavimento_id == fund.id and not any(
        p.id in f.pilares for f in (*fund.blocos, *fund.sapatas)))

    def aceitar(d):
        d.fuste.setValue(1.20)
        d.base.setValue(2.40)
        return True
    assert janela.lancar_tubulao(aceitar)
    assert not janela.concluir_tubulao()                                 # sem pilar: continua esperando
    janela._selecionar_do_3d(frozenset({livre.id}))
    planta.repetirPedido.emit()
    t = fund.tubuloes[0]
    assert t.pilares == [livre.id] and t.fuste == pytest.approx(1.20) and planta.selecao == frozenset({t.id})

    def maior(d):
        d.base.setValue(3.00)
        return True
    assert janela.editar_tubulao(t.id, maior)
    assert fund.tubuloes[0].base == pytest.approx(3.00) and fund.tubuloes[0].altura_base == pytest.approx(1.80)
    assert janela.desfazer_modelo() and janela.desfazer_modelo()
    assert fund.tubuloes == []
