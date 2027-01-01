"""AS.4e: joelho, cumeeira e placa de base com o I soldado de altura variável (D-3690). Oráculos à mão nas docstrings: retas das mesas e equilíbrio."""
from __future__ import annotations

import json
import math
from dataclasses import replace

import numpy as np
import pytest

from estructo.aco import ligacao_guardada as gu
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_portico as po
from estructo.aco import ligacao_tipos as lt
from estructo.aco import secoes as se

ACO = lm.Aco("ASTM A572 Gr. 50", 345.0, 450.0)
VIGA, PILAR = "IV 400/800 × 200 × 8 × 12,5", "IV 300/800 × 200 × 8 × 12,5"


def _p(tipo: str, viga: str = VIGA, pilar: str = PILAR, caso=(0.0,) * 6, vao: float = 6.0, **k) -> lt.Parametros:
    b = lambda nome, perfil: lt.barra_do_perfil(nome, perfil, ACO, 1, vao)  # noqa: E731
    base = po.Portico() if tipo == lt.JOELHO else po.Portico(angulo=-po.INCLINACAO_USUAL, chapa=po.DIAGONAL)
    p = po.sugerir(tipo, b("Viga", viga), b("Pilar", pilar), replace(base, **k))
    p.casos = {"A": caso}
    return p


def _pontos(g: lm.Ligacao, *nomes: str) -> np.ndarray:
    return np.concatenate([q for n in nomes for q in g.peca(n).poligonos])


def _reta(g: lm.Ligacao, nome: str) -> tuple[float, np.ndarray]:
    """(graus com a horizontal, um ponto) da linha média de uma mesa no plano da alma."""
    q = _pontos(g, nome)
    a, b = q[np.lexsort((q[:, 2], q[:, 0]))[[0, -1]]] if np.ptp(q[:, 0]) > np.ptp(q[:, 2]) else q[np.argsort(q[:, 2])[[0, -1]]]
    return math.degrees(math.atan2(b[2] - a[2], b[0] - a[0])), a


def _extremo(g: lm.Ligacao, barra: str) -> lm.Extremo:
    return next(e for e in g.extremos if e.barra == barra)


def _distancia(ponto, reta) -> float:
    """m, no plano XZ, do ponto à reta (graus, ponto)."""
    a, (dx, dz) = math.radians(reta[0]), (ponto - reta[1])[[0, 2]]
    return abs(-math.sin(a) * dx + math.cos(a) * dz)


def test_conicidade_sai_do_nome_da_ponta_e_do_comprimento():
    """De 300 a 800 mm em 6 m: 0,5/6 = 0,08333 m/m. Pela ponta alta a altura cai saindo do nó; pela baixa, cresce."""
    alta, baixa = (lt.barra_do_perfil("P", PILAR, ACO, k, 6.0) for k in (1, 0))
    assert alta.secao.h == pytest.approx(0.800) and alta.cone == pytest.approx(-0.5 / 6)
    assert baixa.secao.h == pytest.approx(0.300) and baixa.cone == pytest.approx(0.5 / 6)
    assert lt.barra_do_perfil("P", "W 360 × 64,0", ACO).cone == 0.0


def test_joelho_mesas_de_fora_retas_e_chapa_na_mesa_de_dentro():
    """Mesa de fora do pilar no prumo e a de cima da viga a 10 %. A de dentro do pilar abre atan(0,5/6) = 4,764° do prumo, para dentro do pórtico em cima; a de baixo da
    viga sobe atan(0,4/6) = 3,814° além dos 5,711° da de cima = 9,525°. A chapa de topo acompanha a mesa de dentro do pilar: normal a −4,764° da horizontal."""
    g = lt.montar(_p(lt.JOELHO))
    assert abs(_reta(g, "Pilar mesa de trás")[0]) == pytest.approx(90.0)
    assert _reta(g, "Pilar mesa ligada")[0] == pytest.approx(90.0 - 4.7636, abs=1e-3)
    assert _reta(g, "Viga mesa superior")[0] == pytest.approx(5.7106, abs=1e-3)
    assert _reta(g, "Viga mesa inferior")[0] == pytest.approx(5.7106 + 3.8141, abs=1e-3)
    n = g.peca("Chapa de topo").normal
    assert abs(n @ [math.cos(math.radians(4.7636)), 0.0, -math.sin(math.radians(4.7636))]) == pytest.approx(1.0)
    assert _extremo(g, "Viga").eixos[0] == pytest.approx([math.cos(math.atan(0.1)), 0.0, math.sin(math.atan(0.1))])
    assert _extremo(g, "Pilar").eixos[0] == pytest.approx([0.0, 0.0, -1.0])


@pytest.mark.parametrize("chapa", [po.VERTICAL, po.HORIZONTAL])
def test_altura_no_extremo_e_a_do_perfil(chapa):
    """Os 800 mm das duas barras valem no nó P, onde o eixo da que chega fura a face da mesa em que a chapa encosta. No corte, a `a` metros de P ao longo da mesa de fora, a altura
    é 0,800 − a·c, com c = 0,4/6 na viga e 0,5/6 no pilar; a alma, de meio a meio das mesas de 12,5 mm, tem 12,5 mm menos."""
    g = lt.montar(_p(lt.JOELHO, chapa=chapa))
    n = g.peca("Chapa de topo").normal
    p = 0.400 * (n if n @ _extremo(g, "Viga" if chapa == po.VERTICAL else "Pilar").eixos[0] > 0 else -n)
    for barra, cone in (("Viga", 0.4 / 6), ("Pilar", 0.5 / 6)):
        e = _extremo(g, barra)
        alma = _pontos(g, f"{barra} alma")
        no_corte = alma[np.abs((alma - e.origem) @ e.eixos[0]) < 1e-6]
        a = float((e.origem - p) @ e.eixos[0])
        assert len(no_corte) == 2 and a > 0.8
        assert float(np.ptp(no_corte @ e.eixos[2])) + 0.0125 == pytest.approx(0.800 - a * cone, abs=5e-5)
        assert float((no_corte @ e.eixos[2]).mean()) == pytest.approx(float(e.origem @ e.eixos[2]), abs=2e-5)     # no meio da altura


def test_chapa_na_diagonal_passa_pelos_cantos_das_faces():
    """As faces de fora das duas barras cruzam-se num canto e as de dentro no outro: o plano da junta passa pelos dois, ainda que as mesas de dentro se inclinem."""
    g = lt.montar(_p(lt.JOELHO, chapa=po.DIAGONAL))

    def canto(nome: str, para_fora: float) -> np.ndarray:
        (a, p), (b, q) = (_reta(g, f"{barra} {nome}") for barra in ("Viga", "Pilar"))
        (a, b), desl = np.radians([a, b]), para_fora * 0.00625
        ua, ub = (np.array([math.cos(v), math.sin(v)]) for v in (a, b))
        # as normais que apontam para fora do pórtico: para cima na viga e para −X no pilar
        na, nb = np.array([-ua[1], ua[0]]) * np.sign(ua[0]), np.array([-ub[1], ub[0]])
        nb = -nb if nb[0] > 0 else nb
        pa, pb = p[[0, 2]] + desl * na, q[[0, 2]] + desl * nb
        t = np.linalg.solve(np.column_stack([ua, -ub]), pb - pa)
        return pa + t[0] * ua
    fora, dentro = canto("mesa superior", 1.0), canto("mesa inferior", -1.0)
    n, meio = g.peca("Chapa de topo").normal[[0, 2]], (_pontos(g, "Chapa de topo").mean(axis=0) + _pontos(g, "Chapa de topo (outro lado)").mean(axis=0))[[0, 2]] / 2
    assert [(fora - meio) @ n, (dentro - meio) @ n] == pytest.approx([0.0, 0.0], abs=5e-5)
    assert np.linalg.norm(fora - dentro) > 1.0


def test_cumeeira_de_altura_variavel():
    """Vigas iguais descendo 10 %, com a altura maior na cumeeira: a chapa fica no prumo, e a mesa de baixo desce 5,711° − 3,814° = 1,896° de cada lado."""
    g = lt.montar(_p(lt.CUMEEIRA))
    assert abs(g.peca("Chapa de topo").normal @ lt.X) == pytest.approx(1.0)
    assert _reta(g, "Viga mesa inferior")[0] == pytest.approx(-1.8965, abs=1e-3)
    assert _reta(g, "Viga (outro lado) mesa inferior")[0] == pytest.approx(1.8965, abs=1e-3)


def test_reacoes_e_momento_no_joelho():
    """N = −30, V = −60 kN e M = 60 kN·m na viga a 10 % (cos = 0,99504, sen = 0,09950), aplicados no eixo dela, soldada, na face da mesa de dentro do pilar. A força no mundo é
    (−30·0,99504 + 60·0,09950, −30·0,09950 − 60·0,99504) = (−23,88; −62,69), e o pé do pilar devolve o contrário, com o momento em relação ao mesmo ponto igual e contrário a M."""
    g = lt.montar(_p(lt.JOELHO, caso=(-30.0, 0.0, -60.0, 0.0, 60.0, 0.0), parafusada=False))
    r = lm.calcular(g)
    f = r.casos[0].reacoes.reshape(-1, 6)
    assert r.casos[0].fator == 1.0
    assert f[:, :3].sum(axis=0) == pytest.approx([23.88, 0.0, 62.69], abs=0.05)
    e = _extremo(g, "Viga")
    m = (np.cross(r.nos - e.aplicacao, f[:, :3]) + f[:, 3:]).sum(axis=0)
    assert m == pytest.approx(-60.0 * e.eixos[1], abs=0.1)


def test_placa_de_base_no_pe_do_pilar():
    """Pé de 300 mm num pilar que chega a 800 em 6 m: a placa vê os 300 mm; a mesa de fora sobe no prumo e a de dentro abre 0,5/6 para +X. No topo do toco, a altura L acima da
    placa, a alma entre os meios das mesas tem 300 − 12,5 + 1000·L·0,5/6."""
    p = lt.sugerir(lt.BASE, None, lt.barra_do_perfil("Pilar", PILAR, ACO, 0, 6.0))
    p.casos = {"A": (-100.0, 0.0, 20.0, 0.0, 30.0, 0.0)}
    g = lt.montar(p)
    alma, t = _pontos(g, "Pilar alma"), p.t_chapa / 1000
    pe, topo = alma[np.isclose(alma[:, 2], t)], alma[~np.isclose(alma[:, 2], t)]
    assert sorted(pe[:, 0]) == pytest.approx([-0.14375, 0.14375])
    alto = topo[0, 2] - t
    assert sorted(topo[:, 0]) == pytest.approx([-0.14375, 0.14375 + alto * 0.5 / 6])
    r = lm.calcular(g)
    assert r.casos[0].fator == 1.0


ARRANJOS = {
    "reto": (lt.JOELHO, {}), "contínuo": (lt.JOELHO, {"fim": po.CONTINUA, "diagonal": 9.5}), "inclinado": (lt.JOELHO, {"fim": po.INCLINADO}),
    "misula de chapas": (lt.JOELHO, {"nervura": 8.0, "misula": po.SOLDADA, "enrijecedor_viga": 8.0}), "deitada": (lt.JOELHO, {"chapa": po.HORIZONTAL}),
    "diagonal": (lt.JOELHO, {"chapa": po.DIAGONAL, "misula": po.NENHUMA}), "soldado": (lt.JOELHO, {"parafusada": False}), "cumeeira": (lt.CUMEEIRA, {}),
    "em pé": (lt.CUMEEIRA, {"chapa": po.VERTICAL}), "cumeeira soldada": (lt.CUMEEIRA, {"parafusada": False}), "quebrada": (lt.CUMEEIRA, {"angulo": 20.0, "angulo_outro": 0.0})}


@pytest.mark.parametrize("nome", ARRANJOS)
@pytest.mark.parametrize("viga, pilar", [(VIGA, PILAR), ("IV 300/500 × 150 × 6,3 × 9,5", "W 460 × 74,0"), ("W 460 × 74,0", "IV 250/500 × 200 × 6,3 × 9,5")])
def test_arranjos_montam_e_fecham(nome, viga, pilar):
    tipo, k = ARRANJOS[nome]
    p = _p(tipo, viga, pilar, **k)
    g = lt.montar(p)
    lm.malhar(g)
    assert bool(g.parafusos) is p.portico.parafusada


def test_guarda_e_le_com_a_ponta_e_o_portico():
    """O arquivo do projeto guarda a ponta, o comprimento e as medidas do pórtico: a ligação lida tem as mesmas peças."""
    p = _p(lt.JOELHO, misula=po.SOLDADA)
    q = gu.ler(json.loads(json.dumps(gu.guardar(p))))
    assert (q.viga.ponta, q.viga.comprimento, q.viga.cone) == (1, 6.0, p.viga.cone) and q.portico == p.portico
    a, b = lt.montar(p), lt.montar(q)
    assert [x.nome for x in a.pecas] == [x.nome for x in b.pecas]
    assert all(np.allclose(u, v) for x, y in zip(a.pecas, b.pecas) for u, v in zip(x.poligonos, y.poligonos))


def test_recusas():
    with pytest.raises(lm.LigacaoInvalida, match="informe o comprimento"):
        lt.barra_do_perfil("Viga", VIGA, ACO, 1, 0.0)
    with pytest.raises(lm.LigacaoInvalida, match="varia mais de"):
        lt.montar(_p(lt.JOELHO, vao=1.0))
    # a viga variável entrou na chapa de topo pela AS.4j; a mesa inclinada do pilar é do joelho
    p = lt.sugerir(lt.TOPO, lt.Barra("Viga", se.secao("W 460 × 74,0"), ACO), lt.barra_do_perfil("Pilar", VIGA, ACO, 1, 6.0))
    p.casos = {"A": (0.0,) * 6}
    with pytest.raises(lm.LigacaoInvalida, match="joelho de pórtico"):
        lt.montar(p)
    p = _p(lt.JOELHO)
    p.portico.misula = po.CORTADA
    with pytest.raises(lm.LigacaoInvalida, match="a mísula é de chapas soldadas"):
        lt.montar(p)


# --- no modelo ---------------------------------------------------------------------------------------------------------
def _pilar_no_modelo(posicao: str):
    from test_barras_no_portico_met20c2 import _barra
    from test_vistas_de_trabalho_met20c import _galpao

    from estructo.modelo import comandos as cm
    from estructo.modelo import ligacoes_modelo as lgm
    p, e = _galpao()
    b = _barra(e, (30.0, 0.0, 0.0), (30.0, 0.0, 6.0), perfil=PILAR, pos_altura=posicao)
    from estructo.geometria import ligacoes_metalicas as gl
    novas = gl.candidatas(e, lgm.BASE, [b.id], {})
    cm.Historico(p).executar(lgm.lancar(e, novas))
    x, = [x for x in e.ligacoes_metalicas if b.id in x.pecas]
    return e, b, next(c for c in e.chapas_metalicas if c.id == x.criadas["CH"])


@pytest.mark.parametrize("posicao", ["Meio", "Abaixo", "Acima"])
def test_placa_no_modelo_centra_na_secao_do_pe(posicao):
    """O pé tem 300 mm: a placa sai do tamanho que essa altura pede, e não do dos 800 mm do topo, e com o meio no meio dos 300, a 0 ou a 150 mm da linha lançada."""
    from estructo.geometria.pecas_de_aco import prismas
    e, b, c = _pilar_no_modelo(posicao)
    xs, ys = zip(*c.contorno)
    assert max(np.ptp(xs), np.ptp(ys)) < 0.600
    centro = np.array(c.ponto((max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2, 0.0))
    q, = prismas(e, {b.id}, inteiras=True)
    pe = q.faces[0]
    assert np.ptp(pe[:, :2], axis=0).max() == pytest.approx(0.300)
    assert centro[:2] == pytest.approx((pe.min(0)[:2] + pe.max(0)[:2]) / 2, abs=1e-6)
    assert np.linalg.norm(centro[:2] - [30.0, 0.0]) == pytest.approx(0.0 if posicao == "Meio" else 0.150, abs=1e-6)


def test_o_cnc_do_modelo_lista_as_tres_chapas(monkeypatch):
    """Com as duas pontas detalhadas, o pilar sai em alma e duas mesas; a peça de eixo a eixo continua de fora, com o motivo."""
    from dataclasses import replace as trocar

    from estructo.aco import fabricacao as fb
    from estructo.aplicacoes import exportar_cnc as ec
    e, b, _c = _pilar_no_modelo("Abaixo")
    f = fb.fabricacao(e)
    m = next(m for m in f.marcas if b.id in m.elementos)
    antes, = [x for x in ec.linhas(e, f=f) if x.marca == (m.perfil or m.marca)]
    assert antes.peca is None and antes.avisos == [ec.EIXO_A_EIXO]
    m.peca = trocar(m.peca, eixo_a_eixo=False)
    linhas = {x.marca.removeprefix(f"{m.perfil or m.marca}-"): x for x in ec.linhas(e, f=f) if x.marca.startswith(m.perfil or m.marca)}
    assert {"ALMA", "MESA1", "MESA2"} <= set(linhas) and all(linhas[k].peca is not None and linhas[k].chapa for k in ("ALMA", "MESA1", "MESA2"))
    assert linhas["ALMA"].descricao.startswith("Alma de IV 300/800")
