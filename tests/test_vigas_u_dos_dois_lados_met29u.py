"""MET.29u: vigas U dos dois lados do apoio na mesma conta, com as costas do mesmo lado ou giradas 180° uma da outra (D-4422).

Oráculos: equilíbrio e simetria. U 8" × 17,10: bf 57,4 mm e centro de gravidade a 14,5 mm das costas; com o eixo lançado no meio da largura, a força corre a 28,7 − 14,5 = 14,2 mm dele.
"""
from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest
from test_ligacoes_do_projeto_met29 import importar, leitura
from test_ligacoes_do_projeto_met29d import aprovada
from test_viga_u_e_tubo_de_topo_met28m import _p as de_topo
from test_viga_u_met29i import U8, _p, calc, com_u  # noqa: F401

from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aplicacoes import importar_ligacoes as il
from estructo.aplicacoes import ligacoes_do_portico as lp
from estructo.aplicacoes import ligacoes_do_projeto as lj
from estructo.aplicacoes.ajustar_ligacao import _Ajustador
from estructo.modelo import elementos as el
from estructo.modelo import ligacoes_projeto as lgp

E = 0.0287 - 0.0145


def _duas(espelhada: bool, casos=(0.0, 0.0, -15.0, 0.0, 0.0, 0.0), dela=None, **campos) -> lt.Parametros:
    p = replace(_p(**campos), casos={"A": casos})
    p = lt.sugerir_outra(p)
    p.outra.casos = {"A": casos if dela is None else dela}
    return replace(p, outra_espelhada=espelhada)


def _reacao(r) -> np.ndarray:
    """(F, M na origem) do apoio."""
    v = r.casos[0].reacoes.reshape(-1, 6)
    return np.concatenate([v[:, :3].sum(axis=0), (np.cross(r.nos, v[:, :3]) + v[:, 3:]).sum(axis=0)])


# --- a conta --------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("espelhada", (False, True))
def test_equilibrio_e_simetria(espelhada):
    """15 kN de cada lado. Giradas 180°, as excentricidades se anulam no apoio; com as costas do mesmo lado, somam 2 · 15 · 14,2 mm = 0,426 kN·m. Nos dois casos a figura é
    simétrica, e os parafusos das duas levam o mesmo."""
    g = lt.montar(_duas(espelhada))
    y = {q.nome: float(np.concatenate(q.poligonos)[:, 1].mean()) for q in g.pecas if q.nome.startswith("Chapa simples")}
    assert len(y) == 2 and y["Chapa simples" + lt.OUTRO] == pytest.approx(y["Chapa simples"] * (1 if espelhada else -1))
    r = lm.calcular(g, rigidez=False)
    assert _reacao(r) == pytest.approx([0, 0, 30.0, -2 * 15 * E if espelhada else 0.0, 0, 0], abs=0.01)
    corte = [[c.corte for q, c in r.casos[0].parafusos.items() if next(b for b in g.parafusos if b.nome == q).pecas[0].endswith(lt.OUTRO) is la] for la in (False, True)]
    assert len(corte[0]) == len(corte[1]) > 0 and sorted(corte[0]) == pytest.approx(sorted(corte[1]), rel=0.02)


@pytest.mark.parametrize("espelhada", (False, True))
def test_os_seis_esforcos_da_outra_chegam_ao_apoio_no_sentido_certo(espelhada):
    """Só a outra viga carregada, em eixos dela: x para fora, y saindo das costas e z para cima. No edifício x é −X; y é −Y quando ela é a primeira girada 180°, e +Y quando é
    o espelho dela. No espelho os momentos em torno de x e de z trocam de sinal, porque (x, y, z) é uma terna esquerda."""
    n, vy, vz, mx, my, mz = dela = (3.0, 2.0, -10.0, 0.1, 0.4, 0.2)
    r = _reacao(lm.calcular(lt.montar(_duas(espelhada, (0.0,) * 6, dela, travada=False)), rigidez=False))
    k = 1 if espelhada else -1
    f = np.array([-n, k * vy, vz])
    eixos = np.array([[-1.0, 0, 0], [0, k, 0], [0, 0, 1.0]])
    m = (-1 if espelhada else 1) * np.array([mx, my, mz]) @ eixos
    onde = np.array([-0.0029, -k * E, 0.0])
    assert -r == pytest.approx(np.concatenate([f, m + np.cross(onde, f)]), abs=0.01)


def test_ajustar_trata_as_duas_de_um_detalhe_so_juntas():
    """O espelho é da ligação, e não da segunda viga: não faz do detalhe dela outro."""
    assert [_Ajustador(_duas(espelhada)).iguais for espelhada in (False, True)] == [True, True]


def test_guardar_ler_e_a_entrada_antiga():
    d = gd.guardar(_duas(True))
    assert gd.ler(d).outra_espelhada and gd.guardar(gd.ler(d)) == d and "outra_espelhada" not in d["outra"]
    assert "outra_espelhada" not in gd.guardar(_duas(False))                               # a assinatura das já guardadas não muda


def test_a_combinacao_que_a_torcao_do_portico_alivia_nao_some_com_as_duas():
    """Como com uma viga só: no plano da chapa, a 14,5 + 6,25 mm, G tem o cortante menor e a torção maior."""
    zero = np.zeros((2, 6))
    a, b = lp.Demanda(["G", "G+Q"], np.array([[0, 0, -18.0, 0, 0, 0], [0, 0, -20.0, 0.35, 0, 0]])), lp.Demanda(["G", "G+Q"], zero)
    pares, rd, fora = [(("a", 0), ("b", 0))], lp.resistencias(U8, 250.0), (lp.desvio(U8),) * 2
    assert {k.split(",")[0] for k in lp.casos_dos_dois_lados({"a": a, "b": b}, pares, rd, fora=fora)[0]} == {"G", "G+Q"}
    assert {k.split(",")[0] for k in lp.casos_dos_dois_lados({"a": a, "b": b}, pares, rd)[0]} == {"G+Q"}


# --- no projeto -----------------------------------------------------------------------------------------------------------
def _com_as_duas(mesmo_lado: bool, perfil: str = U8):
    """A V3 do outro lado da V1 continua na V4; desenhada no mesmo sentido, ela tem as costas do mesmo lado."""
    g = com_u()
    pontos = [(3.0, -2.0), (3.0, 0.0)]
    g.e.pavimentos[1].vigas.append(el.Viga(nome="V4", pontos=pontos if mesmo_lado else pontos[::-1], perfil=perfil))
    return g


def _o_par(g, lida):
    v1 = g.e.pavimentos[1].vigas[0].id
    return next(x for x in lj.sugerir_grupos(lida)[0] if x.no == lgp.VIGA and "outra" in x.entrada and any(q.pecas[1] == v1 for q in x.lugares))


@pytest.mark.parametrize("mesmo_lado", (True, False))
@pytest.mark.parametrize("perfil", (U8, 'U 6" × 12,20'))
def test_as_duas_entram_na_mesma_conta_e_vao_ao_3d(mesmo_lado, perfil):
    g = _com_as_duas(mesmo_lado, perfil)
    lida = leitura(g)
    x = _o_par(g, lida)
    assert x.dois_detalhes is (perfil != U8) and x.entrada.get("outra_espelhada", False) is mesmo_lado and not lj.falta_o_outro_lado(lida, x)
    x = aprovada(g, x)
    assert not importar(g).fora
    x = next(y for y in g.e.ligacoes_projeto if y.id == x.id)
    assert il.situacao(g.e, x).nome == il.NO_3D
    # as chapas das duas no 3D estão do mesmo lado do eixo das vigas, ou uma de cada lado, como na conta
    por_id, xs = {c.id: c for c in g.e.chapas_metalicas}, []
    for q in x.lugares:
        if q.pecas[1] == g.e.pavimentos[1].vigas[0].id:
            m = next(m for m in g.e.ligacoes_metalicas if m.id == q.macro)
            c = next(por_id[i] for i in m.criadas.values() if i in por_id)
            xs.append(c.ponto(*c.contorno[0])[0] - 3.0)
    assert len(xs) == 2 and (xs[0] * xs[1] > 0) is mesmo_lado


@pytest.mark.parametrize("perfil", (U8, 'U 6" × 12,20'))
def test_no_projeto_os_casos_contam_a_excentricidade(perfil):
    """A G de menor cortante e maior torção na chapa fica, como fica com a U sozinha."""
    g = _com_as_duas(True, perfil)
    lida, v1 = leitura(g), g.e.pavimentos[1].vigas[0].id
    v3 = g.e.pavimentos[1].vigas[2].id
    par = [x for x in lida.lugares if len(x.pecas) == 2 and x.pecas[1] == v1 and x.no == lgp.VIGA]
    assert len(par) == 2
    lida.demanda = lambda x: lp.Demanda(["G", "G+Q"], np.array([[0, 0, -18.0, 0, 0, 0], [0, 0, -20.0, 0.35, 0, 0]]) if x.pecas[0] == v3 else np.zeros((2, 6)), ponta=np.zeros(2, int))
    x = lj.nova(lida, par)
    assert len(x.entrada["casos"]) == 2 and "outra" in x.entrada


def _antiga(g, lida):
    """A guardada antes da MET.29u: esforços digitados, as duas no mesmo grupo e sem a outra na conta."""
    x = _o_par(g, lida)
    for k in ("outra", "outra_espelhada"):
        x.entrada.pop(k)
    return aprovada(g, x)


def test_a_guardada_antes_continua_valendo():
    g = _com_as_duas(True)
    lida = leitura(g)
    x = _antiga(g, lida)
    assert lj.falta_o_outro_lado(lida, x) and lgp.assinatura(lj.reler(lida, x).entrada) == lgp.assinatura(x.entrada)


def test_ligar_a_outra_na_ligacao_do_projeto_traz_a_posicao_do_modelo(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    j, g = JanelaPrincipal(), _com_as_duas(True)
    qtbot.addWidget(j)
    j.definir_projeto(g.projeto)
    x = _antiga(g, leitura(g))
    x.resultado = {}
    aberta = j.ligacoes.abrir(x.id)
    assert not aberta.calc.costas.isChecked()
    aberta.calc.dois_lados.setChecked(True)
    assert aberta.calc.costas.isChecked() and aberta.calc.dados().outra_espelhada
    j.ligacoes.fechar()


def test_virar_uma_das_duas_desatualiza_e_reler_acerta():
    g = _com_as_duas(True)
    x = aprovada(g, _o_par(g, leitura(g)))
    v4 = g.e.pavimentos[1].vigas[-1]
    v4.pontos = v4.pontos[::-1]
    s = il.situacao(g.e, x)
    assert s.nome == il.DESATUALIZADA and "virada" in s.motivo
    assert "outra_espelhada" not in lj.reler(leitura(g), x).entrada


def test_a_i_do_outro_lado_que_leva_momento_segue_na_conta_dela():
    """Na alma de uma viga, a I rotulada no pórtico começa pela chapa simples, como a U, e as duas se juntam; a que leva momento, pela chapa de topo, cujos furos não coincidem com
    os da U, e fica à parte. Nas mesas do pilar cada chapa de topo tem os furos dela, e as duas voltam a se juntar (D-4370)."""
    dif, apoio = lp.DoisLados((U8, "W 200 × 15,0"), (0.0, 0.0)), lp.Medida("W 310 × 38,7")
    assert lp.tipo_do_par(lgp.VIGA, [lt.CHAPA_SIMPLES] * 2, apoio, dif) == lt.CHAPA_SIMPLES
    assert lp.tipo_do_par(lgp.VIGA, [lt.CHAPA_SIMPLES, lt.TOPO], apoio, dif) == ""
    assert lp.tipo_do_par(lgp.MESA, [lt.CHAPA_SIMPLES, lt.TOPO], lp.Medida("W 250 × 73,0"), dif) == lt.TOPO


@pytest.mark.parametrize("tipo, apoio", ((lt.TOPO, lt.MESA), (lt.TOPO, lt.ALMA), (lt.SOLDADA, lt.MESA), (lt.SOLDADA, lt.ALMA)))
@pytest.mark.parametrize("espelhada", (False, True))
def test_no_pilar_com_chapa_de_topo_ou_soldada(tipo, apoio, espelhada):
    """Só a outra viga carregada, como na chapa simples. A força entra no centro de gravidade do U, a xg das costas; as duas têm o eixo no plano y = 0 do pilar, e o cg fica a
    57,4/2 − 14,5 = 14,2 mm dele: girada, em y = +e; espelhada, em −e, como a primeira. Na alma do pilar a chapa de topo só serve às espelhadas, que têm a alma no mesmo plano:
    os 4 parafusos atravessam as duas chapas."""
    p = de_topo(U8, tipo, apoio, forcas=(0.0,) * 6)
    p = lt.sugerir_outra(p)
    n, vy, vz, mx, my, mz = 3.0, 2.0, -10.0, 0.1, 0.4, 0.2
    p.outra.casos = {"A": (n, vy, vz, mx, my, mz)}
    p = replace(p, outra_espelhada=espelhada, elemento=40.0)
    if tipo == lt.TOPO and apoio == lt.ALMA and not espelhada:
        with pytest.raises(lm.LigacaoInvalida, match="use a chapa simples"):
            lt.montar(p)
        return
    g = lt.montar(p)
    if tipo == lt.TOPO:
        assert len(g.parafusos) == (8 if apoio == lt.MESA else 4)
    k = 1 if espelhada else -1                                      # (x, y, z) da viga no edifício: (−X, k·Y, Z); no espelho os momentos trocam de sinal
    f, m = np.array([-n, k * vy, vz]), -k * np.array([-mx, k * my, mz])
    face = 0.253 / 2 if apoio == lt.MESA else 0.0086 / 2           # W 250 × 73,0: d 253 e alma de 8,6
    onde = np.array([-face, -k * E, 0.0])
    assert -_reacao(lm.calcular(g, rigidez=False)) == pytest.approx(np.concatenate([f, m + np.cross(onde, f)]), abs=0.005)


# --- a calculadora ----------------------------------------------------------------------------------------------------------
def test_na_calculadora(calc):  # noqa: F811
    calc.tipo.setCurrentIndex(calc.tipo.findData(lt.CHAPA_SIMPLES))
    calc.viga.setCurrentText(U8)
    assert calc.costas.isHidden()
    calc.dois_lados.setChecked(True)
    assert not calc.costas.isHidden() and not calc.dados().outra_espelhada
    calc.costas.setChecked(True)
    calc.trocar_lado(True)
    assert calc.dados().outra_espelhada
    d = calc.dados()
    calc.abrir_dados(d, 5.0, 5.0)
    assert gd.guardar(calc.dados()) == gd.guardar(d)
    calc.viga.setCurrentText("W 200 × 15,0")
    assert calc.costas.isHidden() and not calc.dados().outra_espelhada
