"""MET.28r (D-4375): a torção na ponta da barra em I não depende do trecho dela que entra na análise.

Oráculos: a barra comprida de Vlasov com torção constante e a ponta sem empenar (AISC Design Guide 9, seção 2 e apêndice C), com o I pela linha média
(Cw = Iy·h²/4), e a mesma ligação com mais 3 m de barra na malha, sem a que continua além do corte; na emenda, dos dois lados e com a torção posta nela."""
import math
from dataclasses import replace
from functools import cache, partial

import numpy as np
import pytest

from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_portico as lp
from estructo.aco import ligacao_tipos as lt
from estructo.aco import secoes as se

E = 210e6                                                       # kN/m²
S275 = lm.Aco("S275", 275, 410)
B, H, TF, TW = 0.1, 0.2 - 0.0085, 0.0085, 0.0056                # m, a linha média do I de 200 × 100
I200 = se.secao_i(0.2, B, TW, TF)
IPE400, HE300 = se.secao_i(0.4, 0.18, 0.0086, 0.0135, 0.021), se.secao_i(0.3, 0.3, 0.011, 0.019)
MONO = se.secao_i(0.2, 0.15, 0.0063, 0.0095, b_inf=0.08)
CW = 2 * TF * B ** 3 / 12 * H ** 2 / 4
J = (2 * B * TF ** 3 + H * TW ** 3) / 3
A = math.sqrt(2.6 * CW / J)                                     # 0,8 m: com mais 3 m, a tangente hiperbólica do trecho passa de 0,999


@pytest.mark.parametrize("comprimento", [0.3, 0.6])
def test_o_bimomento_na_ponta_presa_e_o_da_barra_comprida(comprimento):
    """Mx = 0,5 kN·m: na seção presa |B| = a·T, qualquer que seja o corte. Sem a continuação daria a·T·tanh(L/a)."""
    viga = lt.Barra("V1", I200, S275)
    g = lm.Ligacao(pecas=lt.perfil_i(viga, np.zeros(3), comprimento * lt.X, lt.Y, lt.Z), casos=["LC1"], elemento=0.02, e=E / 1000, flambagem=0, extremos=[
        lm.Extremo("V1", np.zeros(3), np.diag([-1.0, -1.0, 1.0]), preso=True),
        lm.Extremo("V1", comprimento * lt.X, np.eye(3), aplicacao=np.zeros(3), esforcos={"LC1": (0, 0, 0, 0.5, 0, 0)}, segue=True)])
    r = lm.calcular(g, rigidez=False)
    x, y, z = r.nos.T
    presa = abs(x) < 1e-6
    # ω de mão: y·z nas mesas e zero na alma
    bimomento = abs(float((r.casos[0].reacoes[presa, 0] * (y * z)[presa]).sum()))
    assert bimomento == pytest.approx(0.5 * A, rel=0.05)
    assert math.tanh(comprimento / A) < 0.9


@pytest.mark.parametrize("de_la", [0.3, 0.6])
def test_o_bimomento_da_emenda_e_o_da_torcao_que_entra_nela(de_la):
    """A viga sem corte nenhum, presa a `de_la` da emenda e carregada a 0,3 m dela. Na emenda |B| = a·T, o da barra comprida de cada lado. Dali à ponta presa, com a torção T e
    φ′ = 0 no fim, B cresce para a·T·(1 + senh λ)/cosh λ, λ = L/a."""
    t, viga = 0.5, lt.Barra("V1", I200, S275)
    g = lm.Ligacao(pecas=lt.perfil_i(viga, -de_la * lt.X, 0.3 * lt.X, lt.Y, lt.Z), casos=["LC1"], elemento=0.02, e=E / 1000, flambagem=0, extremos=[
        lm.Extremo("V1", -de_la * lt.X, np.diag([-1.0, -1.0, 1.0]), preso=True),
        lm.Extremo("V1", 0.3 * lt.X, np.eye(3), aplicacao=np.zeros(3), esforcos={"LC1": (0, 0, 0, t, 0, 0)}, segue=True, emenda=(0.3, de_la))])
    r = lm.calcular(g, rigidez=False)
    x, y, z = r.nos.T
    presa = abs(x + de_la) < 1e-6
    bimomento = abs(float((r.casos[0].reacoes[presa, 0] * (y * z)[presa]).sum()))
    assert bimomento == pytest.approx(A * t * (1 + math.sinh(de_la / A)) / math.cosh(de_la / A), rel=0.06)


def _parametros(nome: str) -> lt.Parametros:
    v, pilar, apoio = lt.Barra("V1", I200, S275), lt.Barra("P1", HE300, S275), lt.Barra("A1", IPE400, S275)
    return {"topo no pilar": lambda: lt.sugerir(lt.TOPO, v, pilar),
            "topo na viga": lambda: lt.sugerir(lt.TOPO, v, apoio, apoio=lt.VIGA, desnivel=100.0),
            "topo inclinada": lambda: lt.sugerir(lt.TOPO, replace(v, sobe=0.2), apoio, apoio=lt.VIGA, desnivel=100.0),
            "soldada": lambda: lt.sugerir(lt.SOLDADA, v, pilar),
            "chapas de mesa": lambda: lt.sugerir(lt.CHAPAS_DE_MESA, v, pilar),
            "emenda de topo": lambda: lt.sugerir(lt.EMENDA_TOPO, v, v),
            "emenda com talas": lambda: lt.sugerir(lt.EMENDA_TALAS, v, v),
            "joelho": lambda: lt.sugerir(lt.JOELHO, v, pilar),
            "joelho deitado": lambda: (lambda p: replace(p, portico=replace(p.portico, chapa=lp.HORIZONTAL)))(lt.sugerir(lt.JOELHO, v, lt.Barra("P1", I200, S275))),
            "cumeeira": lambda: lt.sugerir(lt.CUMEEIRA, v, None),
            "base": lambda: lt.sugerir(lt.BASE, None, lt.Barra("P1", I200, S275)),
            "base de U": lambda: lt.sugerir(lt.BASE, None, lt.Barra("P1", se.secao_u(0.2, 0.075, 0.0085, 0.0115), S275)),
            "topo, mesas diferentes": lambda: lt.sugerir(lt.TOPO, lt.Barra("V1", MONO, S275), pilar),
            "soldada, mesas diferentes": lambda: lt.sugerir(lt.SOLDADA, lt.Barra("V1", MONO, S275), pilar),
            "base, mesas diferentes": lambda: lt.sugerir(lt.BASE, None, lt.Barra("P1", MONO, S275)),
            "chapa simples": lambda: lt.sugerir(lt.CHAPA_SIMPLES, v, apoio, apoio=lt.VIGA),
            "cantoneiras": lambda: lt.sugerir(lt.CANTONEIRAS, v, pilar),
            "assento": lambda: lt.sugerir(lt.ASSENTO, v, pilar)}[nome]()


def _alongar(g: lm.Ligacao, mais: float, presas: bool = False) -> None:
    """Leva o corte da barra carregada, e o das `presas`, `mais` metros para longe da ligação."""
    for k, x in enumerate(g.extremos):
        if x.preso and not presas:
            continue
        eixo = np.asarray(x.eixos, float)[0]
        no_corte = lambda v: abs((v - x.origem) @ eixo) < 1e-6  # noqa: B023, E731
        for q in g.pecas:
            if q.barra == x.barra:
                q.poligonos = [np.array([v + mais * eixo if no_corte(v) else v for v in np.asarray(pol, float)]) for pol in q.poligonos]
        g.extremos[k] = replace(x, origem=x.origem + mais * eixo, aplicacao=x.aplicacao if x.preso or x.aplicacao is not None else x.origem)


def _com_a_torcao_na_emenda(cargas, mx: float, g: lm.Ligacao, malha, areas, x, esforcos) -> np.ndarray:
    """As cargas do corte e `mx`, em volta do eixo da viga, espalhado nas chapas da emenda na proporção da distância ao eixo."""
    f = cargas(g, malha, areas, x, esforcos).reshape(-1, 6)
    nos = np.unique(np.concatenate([malha.quads[np.isin(malha.area, areas[q.nome])].ravel() for q in g.pecas if not q.barra]))
    y, z = malha.nos[nos, 1], malha.nos[nos, 2]
    f[nos, 1] -= mx * z / (y @ y + z @ z)
    f[nos, 2] += mx * y / (y @ y + z @ z)
    return f.ravel()


@cache
def _maiores(nome: str, carga: tuple, mais: float = 0.0, segue: bool | None = None, na_emenda: bool = False) -> dict[str, float]:
    """O maior aproveitamento, em %, da tração (parafuso ou chumbador), do corte no parafuso e da solda. `na_emenda`: 3 m de barra também do outro lado, e −2·Mx posto
    nas chapas e talas da emenda, que deixa Mx de um lado e −Mx do outro."""
    g = lt.montar(replace(_parametros(nome), casos={"LC1": carga}))
    if mais:
        _alongar(g, mais, presas=na_emenda)
    if segue is not None:
        g.extremos = [replace(x, segue=segue and not x.preso) for x in g.extremos]
    g.e, g.flambagem = E / 1000, 0
    with pytest.MonkeyPatch.context() as mp:
        if na_emenda:
            mp.setattr(lm, "_cargas", partial(_com_a_torcao_na_emenda, lm._cargas, -2 * carga[3]))
        r = lm.calcular(g, rigidez=False)
    assert r.casos[0].fator == 1.0
    d: dict[str, float] = {}
    for v in r.verificacoes:
        c = v.conferencia
        for titulo in ("Tração no", "Solda de filete", "Cisalhamento no parafuso"):
            if c.titulo.startswith(titulo):
                d[titulo] = max(d.get(titulo, 0.0), 100 * float(c.aproveitamento))
    return d


TORCAO, NO_PILAR, DE_LADO = (0, 0, -5, 0.3, 0, 0), (-50, 0, 0, 0.3, 0, 0), (0, 0.3, 0, 0, 0, 0)


@pytest.mark.parametrize("nome, carga", [("topo no pilar", TORCAO), ("topo na viga", TORCAO), ("soldada", TORCAO),
                                         ("base", NO_PILAR), ("base de U", NO_PILAR), ("base de U", (-50, 0, -5, 0, 0, 0)), ("topo, mesas diferentes", DE_LADO), ("soldada, mesas diferentes", DE_LADO), ("base, mesas diferentes", DE_LADO)])
def test_a_ligacao_recebe_o_mesmo_que_com_mais_tres_metros_de_barra(nome, carga):
    """Tudo elástico. O trecho curto sozinho daria de um quarto a três quartos a menos, contra a segurança. No U da base e no I de mesas diferentes,
    o cortante no centro de gravidade já torce a barra: Vz num, Vy no outro."""
    aqui, comprida, solto = _maiores(nome, carga), _maiores(nome, carga, 3.0, False), _maiores(nome, carga, 0.0, False)
    for titulo in set(aqui) & {"Tração no", "Solda de filete"}:
        assert aqui[titulo] == pytest.approx(comprida[titulo], rel=0.10, abs=0.3), titulo
    assert solto["Solda de filete"] < 0.76 * comprida["Solda de filete"]


@pytest.mark.lento
@pytest.mark.parametrize("nome, quem, solta", [("chapas de mesa", "Cisalhamento no parafuso", 0.4), ("topo inclinada", "Tração no", 0.75), ("joelho", "Solda de filete", 0.8),
                                               ("joelho deitado", "Solda de filete", 0.75)])
def test_o_mesmo_nas_ligacoes_maiores(nome, quem, solta):
    aqui, comprida, solto = (_maiores(nome, TORCAO, *k)[quem] for k in ((), (3.0, False), (0.0, False)))
    assert aqui == pytest.approx(comprida, rel=0.10)
    assert solto < solta * comprida


@pytest.mark.parametrize("nome, quem", [("emenda de topo", "Tração no"), pytest.param("emenda com talas", "Cisalhamento no parafuso", marks=pytest.mark.lento),
                                        pytest.param("cumeeira", "Tração no", marks=pytest.mark.lento)])
def test_a_emenda_recebe_o_da_torcao_que_entra_nela(nome, quem):
    """A referência tem 3 m de viga dos dois lados e a torção posta na emenda. A tração fica até 11 % abaixo dela: a barra presa a 0,27 m é curta para a teoria. O corte fica 14 % acima, porque
    aqui a torção também atravessa a emenda."""
    carga = (0, 0, 0, 0.3, 0, 0)
    aqui, referencia, solto = (_maiores(nome, carga, *k)[quem] for k in ((), (3.0, False, True), (0.0, False)))
    assert aqui == pytest.approx(referencia, rel=0.15)
    assert solto < 0.5 * referencia


@pytest.mark.parametrize("nome", ["topo no pilar", "topo na viga", "soldada"])
def test_sem_torcao_e_no_plano_da_alma_nada_muda(nome):
    """A força no plano da alma passa pelo centro de torção do I: não há bimomento, e a mola do empenamento não trabalha."""
    carga = (0, 0, -20, 0, -1, 0)
    assert _maiores(nome, carga) == pytest.approx(_maiores(nome, carga, 0.0, False), rel=0.005)


def _onde_segue(p: lt.Parametros) -> list[bool]:
    return [x.segue for x in lt.montar(replace(p, casos={"LC1": TORCAO})).extremos if not x.preso]


@pytest.mark.parametrize("nome, segue", [("topo no pilar", True), ("topo inclinada", True), ("soldada", True), ("chapas de mesa", True), ("emenda de topo", True), ("emenda com talas", True),
                                         ("joelho", True), ("joelho deitado", True), ("cumeeira", True), ("base", True), ("base de U", True),
                                         ("chapa simples", False), ("cantoneiras", False), ("assento", False)])
def test_onde_a_barra_continua(nome, segue):
    """Onde a ligação prende as mesas. Presa pela alma, as mesas empenam livres e o trecho solto é o mais severo; no assento, o trecho quase não muda nada."""
    assert _onde_segue(_parametros(nome)) == [segue]


def test_a_viga_do_outro_lado_tambem_continua():
    p = _parametros("topo no pilar")
    assert _onde_segue(replace(p, outra=replace(p, pilar=None, casos={"LC1": TORCAO}))) == [True, True]


def test_o_t_e_o_tubo_ficam_como_estavam():
    """O T não tem empenamento que conte, e o tubo é fechado."""
    for s in (se.secao_t(0.2, 0.1, 0.0056, 0.0085), se.secao_tubo_retangular(0.2, 0.1, 0.008)):
        assert not lt.segura_o_empenamento(lt.TOPO, s)
