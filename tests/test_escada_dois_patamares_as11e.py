"""AS.11e: a escada de três lances com dois patamares (D-4349) e o patamar preso no edifício (D-4348). As contas de referência estão feitas à mão em cada teste."""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
import pytest

from estructo.aco import conferencia_modelo
from estructo.aco import verificacao_edificio
from estructo.aco.concentrada_no_patamar import NoQuadro
from estructo.aco.conjuntos_soldados import sem_contato
from estructo.aco.secoes import secao
from estructo.aplicacoes import pilares_do_modelo as pdm
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import elementos as el
from estructo.modelo import macros_escada_giro as eg
from tests.test_escada_com_giro_as11 import _mezanino, _pecas, _resolvida, _verificar
from tests.test_macros_metalicas_met20d import _por

ESQUERDA, DIREITA = cj.VIRA_A_ESQUERDA, cj.VIRA_A_DIREITA


def _parametros(**v) -> dict:
    return {"subida": cj.PELA_ALTURA, "altura": 4.5, "espelhos": 25, "lances": cj.TRES_LANCES, "forma": cj.EM_U, "forma2": cj.EM_U, **v}


def _pontos(v: dict, x: float = 3.0, y: float = -0.0825) -> list:
    """O pé e o rumo do primeiro lance para o último subir em y e chegar em (x, y)."""
    g = eg.resolver(cj.ConjuntoMetalico("EL0", cj.ESCADA_LU, [(0.0, 0.0, 0.0), (1.0, 0.0, 0.0)], (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), [], {}), cj.conferir(cj.ESCADA_LU, v))
    s = g.lances[-1]
    topo, d = s.ponto(s.L, 0.0, 0.0), s.d
    R = np.array([[d[1], -d[0], 0.0], [d[0], d[1], 0.0], [0.0, 0.0, 1.0]])               # leva d em +y
    pe = np.array([x, y, 0.0]) - R @ (topo * (1.0, 1.0, 0.0))
    return [tuple(pe), tuple(pe + 3 * R[:, 0])]


def _tres(e, **v):
    v = _parametros(**v)
    return _por(e, cj.ESCADA_LU, _pontos(v), **v)


def _choques(e, c) -> list:
    nome = {i: k for k, i in {**c.criadas, **c.barras}.items()}
    return [(x.tipo, x.texto, [nome.get(i, i) for i in x.pecas]) for x in conferencia_modelo.conferir(e) if not x.tipo.startswith("Encontro")]


def _dois(e, **v):
    """A escada em U de dois lances e 3,40 m, com o patamar preso no edifício."""
    v = {"subida": cj.PELA_ALTURA, "altura": 3.4, "apoio": cj.NO_EDIFICIO, **v}
    return _por(e, cj.ESCADA_LU, _pontos(v), **v)


def _dos_lados(e, folga: float, lados=(-1, 1), altura: float = 3.4, virada: int = 0, comprimento: float = 1.6, **pilar) -> None:
    """Um pilar-parede de 20 cm em cada lado do patamar, ao longo dele, com a face a `folga` da borda; ou um pilar de `perfil` em frente a cada viga."""
    v, onde = pilar.pop("v", None) or {"subida": cj.PELA_ALTURA, "altura": altura}, pilar.pop("x", 3.0)
    g = eg.resolver(cj.ConjuntoMetalico("EL0", cj.ESCADA_LU, _pontos(v, onde), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), [], {}), cj.conferir(cj.ESCADA_LU, v), e).viradas[virada]
    s, pavs = g.primeiro, e.pavimentos
    for lado in lados:
        for x in ((g.frente + 0.033, g.frente + g.comprimento - 0.033) if "perfil" in pilar else (g.frente + g.comprimento / 2,)):
            meia = pilar.get("meia", 0.10)
            y = (g.yb + folga + meia) if lado > 0 else (g.ya - folga - meia)
            p = s.ponto(x, y, 0.0)
            ao_longo_x = abs(s.d[0]) > 0.5
            forma = {"perfil": pilar["perfil"]} if "perfil" in pilar else {"b": comprimento if ao_longo_x else 0.20, "h": 0.20 if ao_longo_x else comprimento}
            e.pilares.append(el.Pilar(nome=f"P{len(e.pilares) + 1}", x=float(p[0]), y=float(p[1]), nasce_pavimento_id=pavs[0].id, morre_pavimento_id=pavs[1].id,
                                      angulo=pilar.get("angulo", 0.0), lances=[el.LancePilar(pavs[1].id, **forma)]))


def _chega(p, e, c, quais) -> tuple[float, float]:
    """kN: (o que os apoios `quais` recebem para baixo, a carga da escada), com 1,25 do peso dos perfis e 1,5 do resto."""
    v = verificacao_edificio.Verificador(p, e, pdm.portico_resolvido(p, e))
    total = sum((1.25 * 78.5 * secao(x.perfil).area + 1.5 * (x.carga_permanente + x.carga_variavel)) * x.comprimento for k, x in _pecas(e, c).items() if k in c.barras)
    chega = 0.0
    for k, fim in quais:
        nomes, f = v.na_ponta(c.barras[k], fim)
        chega -= f[nomes.index("ELU1"), 2]
    return chega, total


PRESAS = (("V1", False), ("V1", True), ("V2", False), ("V2", True))


# ---------------------------------------------------------------------------------------------------- o pé, com a chave embaixo do primeiro degrau
@pytest.mark.parametrize("v", ({}, {"espelhos": 22}, {"espelhos": 20, "chumbador": '3/4"'}, {"espelhos": 21, "frente": 90.0}), ids=("17,9 cm", "15,5 cm", "3/4 e 17 cm", "frente alta"))
def test_a_chave_gira_embaixo_do_primeiro_degrau(v):
    """Os chumbadores ficam depois da chapa lateral do degrau, que está a 1 mm da longarina e tem 8 mm, e antes da chapa de trás dele, com o raio da chave e 1 mm livres."""
    _p, e = _mezanino()
    c = _por(e, cj.ESCADA_LU, _pontos({"subida": cj.PELA_ALTURA, "altura": 3.4, **v}), **{"subida": cj.PELA_ALTURA, "altura": 3.4, **v})
    assert not _choques(e, c)
    s, x = _resolvida(e, c).lances[0], _pecas(e, c)["1.CBE"]
    chave = 1000 * float(max((np.array(q) - s.O) @ s.d for q in x.lugares)) + conferencia_modelo.raio_da_chave({'3/4"': 19.05}.get(v.get("chumbador"), 15.875))
    assert chave <= 280.0 - 4.75 - 1.0 + 1e-6 or chave > 280.0                    # o primeiro degrau vai até 28 cm


# ---------------------------------------------------------------------------------------------------- três lances
def test_reparte_os_espelhos_a_mao():
    """25 em três: o do meio com 25/3 → 9, e os 16 que sobram, 8 e 8. Com 10 no primeiro, os 15 que faltam vão 8 e 7. Com 6 e 7 pedidos, sobram 12."""
    assert eg._repartir(25, 0, 0, 3) == [8, 9, 8] and eg._repartir(25, 10, 0, 3) == [10, 8, 7] and eg._repartir(25, 6, 7, 3) == [6, 7, 12]
    assert eg._repartir(19, 0, 0, 2) == [10, 9] and eg._repartir(19, 12, 0, 2) == [12, 7]
    for pedido in ((25, 20, 4, 3), (5, 0, 0, 3), (19, 18, 0, 2)):
        with pytest.raises(cj.ConjuntoInvalido, match="pelo menos dois espelhos"):
            eg._repartir(*pedido)


def test_tres_lances_em_u_a_mao():
    """4,50 m em 25 espelhos de 18 cm: patamares a 8 × 0,18 = 1,44 m e a 17 × 0,18 = 3,06 m. Cada lance mede 1,148 m por fora e vai a 1,248 m do outro: virando à esquerda e
    depois à direita, o terceiro fica a 2 × 1,248 = 2,496 m do primeiro, no mesmo rumo."""
    _p, e = _mezanino(altura=4.5)
    c = _tres(e, giro=ESQUERDA, giro2=DIREITA)
    g = _resolvida(e, c)
    a, b, z = g.lances
    assert [s.n for s in g.lances] == [8, 9, 8] and [s.O[2] for s in g.lances] == pytest.approx([0.0, 1.44, 3.06])
    assert a.d @ b.d == pytest.approx(-1.0) and a.d @ z.d == pytest.approx(1.0) and (z.O - a.O) @ a.w == pytest.approx(2.496)
    assert a.apoio.id == "V1" and b.partida.id == "V1" and b.apoio.id == z.partida.id == "b.V1" and z.apoio.id == e.pavimentos[1].vigas[0].id
    pecas = _pecas(e, c)
    # a face de cima das vigas fica 4,75 mm, a chapa, abaixo de cada patamar; o U 10" mede 254 mm
    assert pecas["V1"].inicio[2] == pytest.approx(1.44 - 0.00475 - 0.127) and pecas["b.V1"].inicio[2] == pytest.approx(3.06 - 0.00475 - 0.127)
    assert pecas["b.P1"].inicio[2] == 0.0 and pecas["b.P1"].comprimento - pecas["P1"].comprimento == pytest.approx(1.62)
    assert not sem_contato(e) and "patamares de 1,20 × 2,40 e de 1,20 × 2,40 m" in g.resumo and not g.avisos


@pytest.mark.parametrize("v", ({"giro2": DIREITA}, {"forma": cj.EM_L, "forma2": cj.EM_L}, {"forma": cj.EM_L, "forma2": cj.EM_U, "giro": DIREITA, "giro2": DIREITA},
                               {"forma2": cj.EM_L, "giro2": DIREITA}), ids=("U e U", "L e L", "L e U", "U e L"))
def test_tres_lances_sem_choque_e_com_tudo_preso(v):
    p, e = _mezanino(altura=4.5)
    for pilar in e.pilares[:4]:                                                   # sem pilares na escada
        pilar.x += -9.0 if pilar.x < 1.0 else 9.0
    for viga in e.pavimentos[1].vigas:
        viga.pontos = [(x + (-9.0 if x < 1.0 else 9.0), y) for x, y in viga.pontos]
    c = _tres(e, **v)
    assert not sem_contato(e) and not _choques(e, c)
    r = _verificar(p, e)
    nomes = {x.nome for x in r.perfis}
    assert {"EL1 lance 3-partida", "EL1 lance 3-topo", "EL1 lance 2-partida", "EL1-PT", "EL1-b.PT", "EL1-b.quadro", "EL1-b.P4"} <= nomes and "EL1 lance 3-pé" not in nomes
    assert not any("não está no pórtico" in a or "aplique a macro de novo" in a for a in r.avisos), r.avisos


def test_a_carga_dos_tres_lances_chega_aos_apoios():
    p, e = _mezanino(altura=4.5)
    c = _tres(e, giro2=DIREITA)
    chega, total = _chega(p, e, c, [("1.LE1", False), ("1.LD1", False), ("3.LE1", True), ("3.LD1", True), *((f"{q}P{k}", False) for q in eg.PREFIXOS for k in range(1, 5))])
    assert chega == pytest.approx(total, rel=0.01)


def test_segundo_patamar_por_cima_do_pe():
    """As duas viradas em U para o mesmo lado: o segundo lance volta sobre a chegada ao primeiro. Com 8, 9 e 8 espelhos sobram 3,06 − 0,00475 − 0,254 = 2,80 m embaixo do segundo
    patamar; em 3,60 m de altura com 22 espelhos, 7, 8 e 7, sobram 15 × 3,60/22 − 0,25875 = 2,196 m; com 5 e 6 pedidos, 11 × 0,1636 − 0,25875 = 1,54 m e sai o aviso."""
    def resolve(**v):
        v = cj.conferir(cj.ESCADA_LU, _parametros(giro2=ESQUERDA, **v))
        return eg.resolver(cj.ConjuntoMetalico("EL0", cj.ESCADA_LU, [(0.0, 0.0, 0.0), (1.0, 0.0, 0.0)], (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), [], {}), v).avisos
    assert not resolve() and not resolve(altura=3.6, espelhos=22)
    assert resolve(altura=3.6, espelhos=22, primeiro=5, segundo=6)[0].startswith("sobram 1,54 m embaixo do segundo patamar")
    with pytest.raises(cj.ConjuntoInvalido, match="em cima do pé"):
        resolve(primeiro=9, segundo=8)


def test_terceiro_lance_que_cruza_baixo_sobre_o_primeiro():
    """25 espelhos de 18 cm, pisos de 28 cm, longarina de 304,8 mm de altura. Primeira virada em L e segunda em U para o mesmo lado, com 11, 4 e 10 espelhos: o terceiro lance sai
    da cota 15 × 0,18 = 2,70 m e volta sobre o primeiro. O pior ponto é onde ele entra na faixa do primeiro, em cima do décimo degrau, na cota 1,80 m. Ali, a 0,50 m do eixo do
    primeiro e a 1,414 − 0,50 = 0,914 m do começo do terceiro, o eixo da longarina está 0,0573 + 0,914 × 18/28 = 0,6449 m acima da partida e a face de baixo,
    0,1524 × √(1 + (18/28)²) = 0,1812 m abaixo do eixo: sobram 2,70 + 0,6449 − 0,1812 − 1,80 = 1,364 m.
    Com 8, 9 e 8 espelhos, as mesmas viradas passam a mais de 2,10 m, e nada sai. Na U com L, o segundo lance curto também leva o terceiro por cima do primeiro."""
    def resolve(**v):
        v = cj.conferir(cj.ESCADA_LU, _parametros(**v))
        return eg.resolver(cj.ConjuntoMetalico("EL0", cj.ESCADA_LU, [(0.0, 0.0, 0.0), (1.0, 0.0, 0.0)], (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), [], {}), v).avisos
    baixo, = resolve(forma=cj.EM_L, primeiro=11, segundo=4)
    assert baixo.startswith("sobram 1,36 m entre o terceiro lance e o primeiro lance")
    baixo, = resolve(forma2=cj.EM_L, primeiro=11, segundo=5)
    assert "entre o terceiro lance e o primeiro lance" in baixo
    for forma, forma2 in ((cj.EM_L, cj.EM_U), (cj.EM_L, cj.EM_L), (cj.EM_U, cj.EM_L), (cj.EM_U, cj.EM_U)):
        assert not resolve(forma=forma, forma2=forma2) and not resolve(forma=forma, forma2=forma2, giro2=DIREITA)
    # para o outro lado o terceiro lance se afasta do primeiro, por mais curto que seja o do meio
    assert not resolve(forma=cj.EM_L, giro2=DIREITA, primeiro=11, segundo=4)


def test_volta_do_arquivo_e_aplica_de_novo(tmp_path):
    from estructo.modelo import arquivo_provisorio as arq
    p, e = _mezanino(altura=4.5)
    c = _tres(e, giro2=DIREITA)
    arq.salvar(p, tmp_path / "x.json")
    lido = arq.abrir(tmp_path / "x.json").edificios[0]
    assert lido.conjuntos_metalicos == e.conjuntos_metalicos and not sem_contato(lido)
    ids = dict(c.barras)
    cm.aplicar(e, cj.lancar(e, replace(c, parametros={**c.parametros, "entre": 0.30})))
    assert ids.items() <= e.conjuntos_metalicos[0].barras.items()                 # o patamar mais largo ganha uma travessa
    cm.aplicar(e, cj.lancar(e, replace(c, parametros={**c.parametros, "lances": cj.DOIS_LANCES})))        # o segundo patamar e o terceiro lance saem
    c = e.conjuntos_metalicos[0]
    assert not any(k.startswith(("b.", "3.")) for k in (*c.barras, *c.criadas)) and c.barras["1.LE1"] == ids["1.LE1"]


# ---------------------------------------------------------------------------------------------------- patamar preso no edifício
def test_patamar_no_concreto_a_mao():
    """Pilar-parede com a face a 30 cm de cada borda: a chapa de topo, de 9,5 mm, termina na face, e a barra segue 5 mm para dentro dela. Com 6 cm, a viga do lado recua os
    12 − 6 = 6 cm que faltam para a ligação caber."""
    for folga, recuo in ((0.30, 0.0), (0.06, 0.06)):
        _p, e = _mezanino()
        _dos_lados(e, folga)
        c = _dois(e)
        g, pecas = _resolvida(e, c).viradas[0], _pecas(e, c)
        assert set(g.presos) == {-1, 1} and all(x.onde == eg.NO_PILAR and x.q.face == pytest.approx(folga, abs=1e-6) for y in g.presos.values() for x in y)
        assert g.recuo(1) == pytest.approx(recuo, abs=1e-6) and pecas["V1"].comprimento == pytest.approx(g.yb - g.ya + 2 * (folga + 0.005))
        assert abs(pecas["VE"].inicio[0] - pecas["VD"].inicio[0]) == pytest.approx(g.yb - g.ya - 0.065989 - 2 * recuo, abs=1e-4)
        assert not any(k.startswith("P") and k[1:].isdigit() for k in c.barras) and pecas["CC1"].chumbador and len(pecas["CC1"].lugares) == 4
        assert not sem_contato(e) and not _choques(e, c)


@pytest.mark.parametrize("pilar, face, parede", [
    (dict(folga=0.02, perfil="HP 250 × 62,0", meia=0.123), 0.143 - 0.0105 / 2, 10.5), (dict(folga=0.20, perfil="W 310 × 38,7", meia=0.0825), 0.2825 - 0.0058 / 2, 5.8),
    (dict(folga=0.10, perfil="HP 250 × 62,0", meia=0.123, angulo=math.pi / 2), 0.10, 10.7)], ids=("alma do HP", "alma do W", "mesa do HP"))
def test_patamar_no_pilar_de_aco_a_mao(pilar, face, parede):
    """O centro do pilar está a folga + meia da borda: de frente para a alma, a face dela fica meia espessura antes; de frente para a mesa, na própria folga."""
    p, e = _mezanino()
    _dos_lados(e, **pilar)
    c = _dois(e)
    g = _resolvida(e, c).viradas[0]
    assert all(x.onde == eg.NO_PILAR_DE_ACO and x.q.alma == pytest.approx(face, abs=1e-4) and x.parede == pytest.approx(parede) for y in g.presos.values() for x in y)
    assert not sem_contato(e) and not _choques(e, c)
    r = _verificar(p, e)
    uma = next(x for x in r.perfis if x.nome == "EL1-CE1").verificacoes
    # do furo à solda: 10 mm de folga e 35 mm de borda; do furo ao apoio do pórtico, mais 5 mm. A chapa cabe entre as mesas do U 10", 8 mm
    # longe delas: 254 − 2 × (11,1 + 8) = 216 mm, mais que os 20 cm de dois parafusos
    passos = {q.simbolo: q.valor for q in next(v for v in uma if v.nome == "Parafusos do apoio no edifício").passos}
    assert passos["braço"] == pytest.approx(1000 * (eg.FOLGA_NO_TOPO + 0.005) + 1000 * eg.me.BORDA_NO_TOPO) and passos["parafusos"] == 3
    assert all(v.aproveitamento <= 1.0 for x in r.perfis if x.nome.startswith("EL1") for v in x.verificacoes)


@pytest.mark.parametrize("pilar", (dict(folga=0.10), dict(folga=0.02, perfil="HP 250 × 62,0", meia=0.123)), ids=("concreto", "aço"))
def test_a_carga_do_patamar_vai_para_o_edificio(pilar):
    """Sem pilaretes, o que não desce pelo pé nem chega na viga de cima entra no edifício pelas quatro pontas da V1 e da V2, sem momento nenhum nelas."""
    p, e = _mezanino()
    _dos_lados(e, **pilar)
    c = _dois(e)
    chega, total = _chega(p, e, c, [("1.LE1", False), ("1.LD1", False), ("2.LE1", True), ("2.LD1", True), *PRESAS])
    assert chega == pytest.approx(total, rel=0.01)
    v = verificacao_edificio.Verificador(p, e, pdm.portico_resolvido(p, e))
    for k, fim in PRESAS:
        _nomes, f = v.na_ponta(c.barras[k], fim)
        assert np.abs(f[:, 3:]).max() < 1e-6 and f[:, 2].max() < 0.0


def test_as_forcas_do_portico_na_ligacao_do_patamar():
    """A conta da chapa CE1 leva a reação da V1 no começo dela, e a CE2 a do fim; a V2 anda ao contrário: CE3 no fim e CE4 no começo."""
    p, e = _mezanino()
    _dos_lados(e, folga=0.10, lados=(-1, 1))
    c = _dois(e)
    v, r = verificacao_edificio.Verificador(p, e, pdm.portico_resolvido(p, e)), _verificar(p, e)
    com = NoQuadro(v, [i for k, i in c.barras.items() if k in eg.VIGAS or k[0] == "T"], [])
    for nome, k, fim in (("CE1", "V1", False), ("CE2", "V1", True), ("CE3", "V2", True), ("CE4", "V2", False)):
        so_distribuida, (_nomes, f) = v.na_ponta(c.barras[k], fim)[1], com.na_ponta(c.barras[k], fim)
        assert np.linalg.norm(f[:, :3], axis=1).max() > np.linalg.norm(so_distribuida[:, :3], axis=1).max()          # os 2,5 kN junto da ponta (D-4448)
        solda = next(y for x in r.perfis if x.nome == f"EL1-{nome}" for y in x.verificacoes if y.nome == "Solda da chapa do apoio no edifício")
        # F e M = V·5 mm num filete dos dois lados da alma: a maior das combinações
        q = max(math.hypot(a, b, z) for a, b, z in f[:, :3])
        assert {y.simbolo: y.valor for y in solda.passos}["F"] == pytest.approx(q, rel=0.02)


@pytest.mark.parametrize("pilar, texto", [
    (dict(folga=0.02), "a menos de 6 cm da borda"), (dict(folga=0.60), "falta um pilar ou uma viga na altura do patamar, a até 50 cm da borda"), (dict(folga=0.10, comprimento=1.15), "estreita para a chapa"),
    (dict(folga=0.10, lados=(1,)), "patamar com pilaretes no lugar do apoio no edifício: à direita, falta")])
def test_sem_apoio_ficam_os_pilaretes(pilar, texto):
    _p, e = _mezanino()
    _dos_lados(e, **pilar)
    c = _dois(e)
    g = _resolvida(e, c)
    assert any(texto in x for x in g.avisos), g.avisos
    lados = pilar.get("lados", ())
    assert set(g.viradas[0].presos) == set(lados) and {f"P{k}" for k in range(1, 5)} & set(c.barras) == ({"P1", "P3"} if lados else {"P1", "P2", "P3", "P4"})
    assert not sem_contato(e)


@pytest.mark.parametrize("folga, lado", [(0.45, 0.20), (0.45, 0.60), (0.10, 0.60)])
def test_a_espessura_do_pilar_e_inteira(folga, lado):
    """A busca para a 50 cm da borda, mas o concreto atrás da face é o pilar todo."""
    p, e = _mezanino()
    _dos_lados(e, folga, meia=lado / 2)
    for x in e.pilares[4:]:
        x.lances[0].b, x.lances[0].h = (lado if v == 0.20 else v for v in (x.lances[0].b, x.lances[0].h))
    c = _dois(e)
    assert all(x.espessura == pytest.approx(lado) and x.q.face == pytest.approx(folga) for y in _resolvida(e, c).viradas[0].presos.values() for x in y)
    r = _verificar(p, e)
    assert max(v.aproveitamento for x in r.perfis if x.nome.startswith("EL1-CE") for v in x.verificacoes) < 1.0


@pytest.mark.parametrize("acima", (0.0, -0.05, 0.05))
def test_patamar_na_viga_lancada_como_barra(acima):
    """Uma barra W 410 ao longo de cada lado, sobre dois pilares-barra, com o alto na cota do piso do patamar, 5 cm abaixo ou acima dela: o eixo dela fica noutra cota que o da viga
    do patamar, e a carga chega a ela por inteiro."""
    from estructo.modelo import barras_metalicas as bm
    p, e = _mezanino()
    v = {"subida": cj.PELA_ALTURA, "altura": 3.4}
    g = eg.resolver(cj.ConjuntoMetalico("EL0", cj.ESCADA_LU, _pontos(v), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), [], {}), cj.conferir(cj.ESCADA_LU, v), e).viradas[0]
    s, z = g.primeiro, 34.0 / 19 + acima - 0.399 / 2
    for y in (g.ya - 0.17, g.yb + 0.17):
        a, b = (s.ponto(x, y, z) for x in (g.frente - 0.8, g.frente + g.comprimento + 0.8))
        e.barras_metalicas.append(bm.BarraMetalica(nome=f"B{len(e.barras_metalicas) + 1}", inicio=tuple(map(float, a)), fim=tuple(map(float, b)), perfil="W 410 × 38,8", funcao="Viga de cobertura"))
        for q in (a, b):
            e.barras_metalicas.append(bm.BarraMetalica(nome=f"B{len(e.barras_metalicas) + 1}", inicio=(float(q[0]), float(q[1]), 0.0), fim=(float(q[0]), float(q[1]), float(z)), perfil="HP 250 × 62,0", funcao=bm.PILAR))
    c = _dois(e)
    assert all(x.onde == eg.NA_VIGA and x.q.aco for y in _resolvida(e, c).viradas[0].presos.values() for x in y) and not sem_contato(e)
    chega, total = _chega(p, e, c, [("1.LE1", False), ("1.LD1", False), ("2.LE1", True), ("2.LD1", True), *PRESAS])
    assert chega == pytest.approx(total, rel=0.01)
    assert {f"EL1-CE{k}" for k in range(1, 5)} <= {x.nome for x in _verificar(p, e).perfis}


@pytest.mark.parametrize("acima", (0.0, 0.05))
@pytest.mark.parametrize("viga", ({"b": 0.20, "h": 0.60}, {"perfil": "W 410 × 38,8"}), ids=("concreto", "aço"))
def test_patamar_na_viga_do_edificio(viga, acima):
    """Uma viga ao longo de cada lado do patamar, num pavimento intermediário com o topo dela no piso do patamar ou 5 cm acima."""
    from estructo.modelo import Pavimento
    p, e = _mezanino()
    cota = 34.0 / 19 + acima
    e.pavimentos.insert(1, Pavimento("Meio", cota, cota, "Tipo"))
    for x in e.pilares:
        x.lances.insert(0, el.LancePilar(e.pavimentos[1].id, perfil="HP 250 × 62,0"))
    v = {"subida": cj.PELA_ALTURA, "altura": 3.4}
    g = eg.resolver(cj.ConjuntoMetalico("EL0", cj.ESCADA_LU, _pontos(v), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), [], {}), cj.conferir(cj.ESCADA_LU, v), e).viradas[0]
    s, b = g.primeiro, 0.10 if "b" in viga else 0.07
    for y in (g.ya - 0.15 - b, g.yb + 0.15 + b):
        pontas = [s.ponto(x, y, 0.0) for x in (g.frente - 1.0, g.frente + g.comprimento + 1.0)]
        for q in pontas:
            e.pilares.append(el.Pilar(nome=f"P{len(e.pilares) + 1}", x=float(q[0]), y=float(q[1]), nasce_pavimento_id=e.pavimentos[0].id, morre_pavimento_id=e.pavimentos[1].id,
                                      lances=[el.LancePilar(e.pavimentos[1].id, **({"b": 0.2, "h": 0.2} if "b" in viga else {"perfil": "HP 250 × 62,0"}))]))
        e.pavimentos[1].vigas.append(el.Viga(nome=f"V{10 + len(e.pavimentos[1].vigas)}", pontos=[tuple(map(float, q[:2])) for q in pontas], apoios=[x.id for x in e.pilares[-2:]], **viga))
    c = _dois(e)
    g = _resolvida(e, c)
    assert not g.avisos and all(x.onde == eg.NA_VIGA for y in g.viradas[0].presos.values() for x in y)
    assert not sem_contato(e) and not _choques(e, c)
    r = _verificar(p, e)
    assert {f"EL1-CE{k}" for k in range(1, 5)} <= {x.nome for x in r.perfis} and max(v.aproveitamento for x in r.perfis if x.nome.startswith("EL1-CE") for v in x.verificacoes) < 1.0
    chega, total = _chega(p, e, c, [("1.LE1", False), ("1.LD1", False), ("2.LE1", True), ("2.LD1", True), *PRESAS])
    assert chega == pytest.approx(total, rel=0.01) and not any("aplique a macro de novo" in a for a in r.avisos), r.avisos


def test_so_o_segundo_patamar_no_edificio():
    p, e = _mezanino(altura=4.5)
    v = _parametros(giro2=DIREITA, apoio=cj.NO_EDIFICIO)
    _dos_lados(e, 0.10, v=v, virada=1)
    c = _tres(e, giro2=DIREITA, apoio=cj.NO_EDIFICIO)
    g = _resolvida(e, c)
    assert not g.viradas[0].presos and set(g.viradas[1].presos) == {-1, 1} and g.avisos[0].startswith("patamar com pilaretes")
    assert {"P1", "P4"} <= set(c.barras) and "b.P1" not in c.barras and "b.CE1" in c.criadas
    assert not sem_contato(e)
    assert {"EL1-P1", "EL1-b.CE4"} <= {x.nome for x in _verificar(p, e).perfis}


def test_guarda_corpo_nos_dois_patamares():
    """Por fora, do pé ao topo: o corrimão segue por cima dos dois pisos, 0,92 m menos meio tubo acima de 1,44 e de 3,06 m."""
    _p, e = _mezanino(altura=4.5)
    c = _tres(e, giro=ESQUERDA, giro2=ESQUERDA)
    por_fora = [c.barras[k] for k in ("1.LD1", "VD", "V2", "VE", "2.LD1", "b.VD", "b.V2", "b.VE", "3.LD1")]
    g = _por(e, cj.GUARDA_CORPO, base=por_fora)
    pecas = _pecas(e, g)
    altos = {round(x.inicio[2], 3) for k, x in pecas.items() if "CI" in k and k in g.barras and abs(x.inicio[2] - x.fim[2]) < 1e-6}
    assert all(any(abs(z - (piso + 0.92 - 0.0211)) < 0.002 for z in altos) for piso in (1.44, 3.06)), altos
    placas = [x for k, x in pecas.items() if ".PL" in k and x.nome.startswith("GC1") and abs(x.normal[2]) > 0.999]
    assert {round(x.origem[2] - x.espessura / 2000, 3) for x in placas} == {1.44, 3.06}
