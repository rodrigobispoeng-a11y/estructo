"""K.9d4 (D-2800/D-2801): as escadas em L, em U e helicoidal lançadas no modelo do edifício, com as reações nos apoios.

Caso à mão sobre o do K.9a2 (Fundação e Tipo, 3,00 m; pilares 20 × 20 em (0; 0), (4; 0), (0; 3), (4; 3); V1 em y = 0 e V2
em y = 3 no nível da planta, VE1 em x = 0 no nível auxiliar 1, a 1,40 m abaixo). Escada E1 em L, b = 1,00, h = 0,12, espelho
17,5 cm, piso 28 cm, pé no meio da VE1 em (0; 1,38), partindo para +x e virando à esquerda, para +y:

- espelhos: 1,40 / 0,175 = 8, quatro por lance; cada lance tem 4 × 0,28 = 1,12 m;
- chegada em x = 1,12 + 0,50 = 1,62 e y = 1,38 + 0,50 + 1,12 = 3,00: no eixo da V2;
- áreas em planta: lances 2 × 1,12 × 1,00 = 2,24 m²; patamar 1,00 m²; total 3,24 m²;
- 1/cos α = √(0,28² + 0,175²) / 0,28 = 0,3301893396 / 0,28 = 1,179247642;
- volume: 0,12 × (2,24 × 1,179247642 + 1,00) + 2,24 × 0,175 / 2 = 0,436981766 + 0,196 = 0,632981766 m³;
  PP 25 × 0,632981766 = 15,82454415 kN; revestimento de 1,0 kN/m², na
  área inclinada dos lances (D-1676): 2,24 × 1,179247642 + 1,00 = 3,641514718 kN;
- os dois lances e os dois apoios são iguais e a escada é simétrica no eixo a 45°: metade do peso em cada ponta, e o
  empuxo de uma ponta é o da outra refletido nesse eixo.
"""
import math

import pytest

from estructo.analitico import cargas as cg
from estructo.analitico import escadas as ae
from estructo.analitico import grelha, portico
from estructo.analitico import transferencia as tr
from estructo.analitico.solver import snapshot as ss
from estructo.escadas_especiais import no_modelo as nm
from estructo.modelo import Criterio
from estructo.modelo import comandos as cmd
from estructo.modelo import elementos as el
from estructo.modelo import escadas as esc
from estructo.modelo import escadas_giro as eg
from estructo.modelo.niveis import NivelVinculado as N

from test_nivel_auxiliar_k9a2 import _caso as caso_k9a2

PP, REV = 15.82454415, 2.24 * 1.179247642 + 1.00
LIM = esc.limites_de_conforto()


def _em_l(**k):
    return el.Escada(**{**dict(nome="E1", id="E1", tipo="Em L", pontos=[(0.0, 1.38), (1.0, 1.38)], largura=1.0, espessura=0.12,
                               espelho=0.175, piso=0.28, desnivel_inicio=1.40, desnivel_fim=0.0,
                               cargas=[el.CargaAplicada("Permanente", 1.0, "revestimento")]), **k})


def _caso(**k):
    proj, ed, tipo = caso_k9a2()
    e1 = _em_l(**k)
    tipo.escadas.append(e1)
    return proj, ed, tipo, e1


def _resultante(snap, x0=0.0, y0=0.0):
    """{caso: (Fz, Mx, My) em (x0; y0)} do que a escada põe nas barras."""
    nos, geo, soma = {n.id: n for n in snap.nos}, {b.id: b for b in snap.barras}, {}

    def junta(caso, f, m, x, y):
        s = soma.setdefault(caso, [0.0, 0.0, 0.0])
        s[0] += f
        s[1] += m[0] + (y - y0) * f
        s[2] += m[1] - (x - x0) * f
    for c in snap.cargas:
        if c.origem[0].elemento_id == "E1":
            a, z = nos[geo[c.barra_id].no_i], nos[geo[c.barra_id].no_j]
            L = math.dist((a.x, a.y, a.z), (z.x, z.y, z.z))
            s0, s1 = c.trecho or (0.0, L)
            t = (s0 + s1) / 2 / L
            junta(c.caso, c.q[2] * (s1 - s0), (0, 0), a.x + t * (z.x - a.x), a.y + t * (z.y - a.y))
    for c in snap.cargas_concentradas:
        if c.origem[0].elemento_id == "E1":
            junta(c.caso, 0.0, c.momento, 0, 0) if not c.forca[2] else pytest.fail("a escada só concentra momento")
    return soma


# --- geometria ------------------------------------------------------------------------------------------------------
def test_geometria_em_l_a_mao():
    e = _em_l()
    assert el.validar_escada(e, "") == []                                  # 2 × 17,5 + 28 = 63 cm (Blondel)
    assert esc.numero_de_espelhos(e) == 8 and eg.numero_de_degraus(e) == (4, 4)
    assert esc.area_projetada(e) == pytest.approx(3.24, rel=1e-9)
    assert esc.volume(e) == pytest.approx(0.632981766, rel=1e-7)
    assert esc.comprimento(e) == pytest.approx(3.24, rel=1e-9)            # 1,12 + 0,50 + 0,50 + 1,12
    assert sorted((round(x, 6), round(y, 6)) for x, y in esc.contorno(e)) == sorted(
        [(0, 0.88), (2.12, 0.88), (2.12, 3.0), (1.12, 3.0), (1.12, 1.88), (0, 1.88)])
    p = eg.pontas(e)
    assert [round(v, 6) for q in p["topo"][0] for v in q] in ([2.12, 3.0, 1.12, 3.0], [1.12, 3.0, 2.12, 3.0])
    assert p["patamar"][1] == pytest.approx(0.70) and p["topo"][1] == pytest.approx(1.40)


def test_geometria_em_u_e_helicoidal_a_mao():
    """Em U: 5 + 3 degraus de 0,28, b = 1,00, patamar 1,10, vão 0,20; área 8 × 0,28 × 1,00 + 1,10 × 2,20 = 4,66 m²; a
    chegada fica a (5 − 3) × 0,28 = 0,56 m do pé em x, na faixa de y = 1,38 + 0,70 a 1,38 + 1,70.
    Helicoidal: 8 × 0,28 = 2,24 m no eixo, R = 1,40: β = 1,60 rad; a chegada em (R sen β; R − R cos β)."""
    u = _em_l(tipo="Em U", degraus_lance1=5, vao_central=0.20, patamar_comprimento=1.10)
    assert esc.area_projetada(u) == pytest.approx(4.66, rel=1e-9)
    ys = sorted(q[1] for q in eg.pontas(u)["topo"][0])
    assert ys == pytest.approx([1.38 + 0.70, 1.38 + 1.70]) and eg.pontas(u)["topo"][0][0][0] == pytest.approx(0.56)
    assert max(x for x, _y in esc.contorno(u)) == pytest.approx(5 * 0.28 + 1.10)
    h = _em_l(tipo="Helicoidal", raio=1.40)
    a, b = eg.pontas(h)["topo"][0]
    assert ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) == pytest.approx((1.4 * math.sin(1.6), 1.38 + 1.4 - 1.4 * math.cos(1.6)))
    assert esc.area_projetada(h) == pytest.approx(2.24, rel=1e-9)         # b·R·β


@pytest.mark.parametrize("campos, campo", [
    (dict(espelho=0.18), "espelho"), (dict(tipo="Helicoidal", raio=0.45), "raio"),
    (dict(tipo="Helicoidal", raio=0.30, largura=0.5), "raio"), (dict(degraus_lance1=8), "degraus_lance1"),
    (dict(giro="Frente"), "giro"), (dict(tipo="Em U", vao_central=-0.1), "vao_central")])
def test_dados_que_nao_fecham_sao_recusados(campos, campo):
    assert [c for c, _t in eg.problemas(_em_l(**campos))] == [campo]


@pytest.mark.parametrize("tipo", el.TIPOS_ESCADA_GIRO)
@pytest.mark.parametrize("giro", el.GIROS_ESCADA)
def test_malhas_fechadas_com_o_volume_da_escada(tipo, giro):
    """O sólido do 3D: malha fechada (cada lado em dois triângulos, em sentidos opostos) e o volume da conta à mão; na
    helicoidal o fundo é regrado entre as duas bordas e, com este raio, o volume da malha sai até 4 % maior; o do sólido
    inteiro, sem o recorte com a viga, é o exato."""
    from collections import Counter

    from estructo.geometria import solidos
    _proj, ed, _tipo, e1 = _caso(tipo=tipo, giro=giro, raio=1.40)
    total = 0.0
    assert sum(s.volume for s in solidos.solidos_do_elemento(ed, "E1")) == pytest.approx(esc.volume(e1), rel=1e-6)
    pecas = solidos.solidos_do_elemento(ed, "E1")
    assert pecas
    for s in pecas:
        if not isinstance(s, solidos.SolidoMalha):                         # o patamar é um prisma reto
            assert s.id.endswith("patamar") and s.altura == pytest.approx(e1.espessura)
            total += s.volume
            continue
        lados = Counter((t[i], t[(i + 1) % 3]) for t in s.triangulos for i in range(3))
        assert all(n == 1 and lados[(b, a)] == 1 for (a, b), n in lados.items())
        v = s.vertices
        for t in s.triangulos:                                             # sem triângulo achatado (suja o realce do 3D)
            p, q, r = (v[i] for i in t)
            u, w = [b - a for a, b in zip(p, q)], [b - a for a, b in zip(p, r)]
            assert math.hypot(u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]) > 1e-6
        parcela = sum(v[a][0] * (v[b][1] * v[c][2] - v[c][1] * v[b][2]) - v[a][1] * (v[b][0] * v[c][2] - v[c][0] * v[b][2])
                      + v[a][2] * (v[b][0] * v[c][1] - v[c][0] * v[b][1]) for a, b, c in s.triangulos) / 6
        assert parcela > 0
        total += parcela
    assert total == pytest.approx(esc.volume(e1), rel=0.04 if tipo == "Helicoidal" else 1e-6)


def test_espelhar_troca_o_giro():
    _p, ed, tipo, e1 = _caso()
    antes = esc.contorno(e1)
    cmd.aplicar(ed, cmd.espelhar(ed, ["E1"], (2.0, 0.0), (2.0, 1.0), apagar_originais=True))
    (r,) = tipo.escadas
    assert r.giro == "Direita"
    assert sorted((round(4 - x, 9), round(y, 9)) for x, y in esc.contorno(r)) == sorted((round(x, 9), round(y, 9)) for x, y in antes)


# --- reações --------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("campos", [dict(), dict(giro="Direita"), dict(tipo="Em U", degraus_lance1=5),
                                    dict(tipo="Helicoidal", raio=1.40, giro="Direita"),
                                    dict(apoios=[el.ApoioEscada("Viga", "V1", "Patamar")])])
def test_reacoes_em_equilibrio(campos):
    """Estática: as ações nos apoios somam 1 kN para baixo, empuxo nulo e, em volta da origem da planta, o momento do peso
    no centro de gravidade em planta da carga por área (o da figura do contorno, pela fórmula dos polígonos). A divisão entre
    as pontas só tem conta à mão na escada simétrica; nas outras vale a validação do motor (K.9d1)."""
    e = _em_l(**campos)
    c = esc.contorno(e)
    A = sx = sy = 0.0
    for (x0, y0), (x1, y1) in zip(c, c[1:] + c[:1]):
        k = x0 * y1 - x1 * y0
        A, sx, sy = A + k / 2, sx + (x0 + x1) * k / 6, sy + (y0 + y1) * k / 6
    F, M = [0.0] * 3, [0.0] * 3
    for ponta, r in nm.reacoes(e)["carga"].items():
        (a, b), z = eg.pontas(e)[ponta]
        x, y, f = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2, r.forca
        F = [u + v for u, v in zip(F, f)]
        M = [u + v for u, v in zip(M, (r.momento[0] + y * f[2] - z * f[1], r.momento[1] + z * f[0] - x * f[2],
                                       r.momento[2] + x * f[1] - y * f[0]))]
    assert F == pytest.approx([0.0, 0.0, -1.0], abs=1e-6)
    assert M == pytest.approx([-sy / A, sx / A, 0.0], abs=0.004)          # m por kN: malha do arco em cordas


def test_vertical_e_momentos_na_grelha():
    """Metade do peso em cada ponta: o pé nas barras da VE1 (grelha do nível 1) e o topo nas da V2 (nível 0). O momento
    da reação que não é uniforme na largura chega junto: nas duas grelhas somadas, com o empuxo × desnível, a escada
    fica em equilíbrio com o peso no centro de gravidade dela."""
    proj, ed, tipo, e1 = _caso()
    assert [(p.ponta, p.grelha[2]) for p in ae.pontas(ed)] == [("pé", 1), ("topo", 0)]
    for nivel, alvo, ponta in ((1, "VE1", "pé"), (0, "V2", "topo")):
        snap = cg.carregar_grelha(proj, ed, grelha.gerar(proj, ed, tipo.id, nivel=nivel), tipo.id)
        barras = {b.id: b.origem[0].elemento_id for b in snap.barras}
        assert {barras[c.barra_id] for c in snap.cargas if c.origem[0].elemento_id == "E1"} == {alvo}
        a, b = eg.pontas(e1)[ponta][0]
        r = _resultante(snap, (a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        assert -r["PP"][0] == pytest.approx(PP / 2, rel=2e-3)
        assert -r["Permanente"][0] == pytest.approx(REV / 2, rel=2e-3)
        u = nm.reacoes(e1)["PP"][ponta].momento
        assert r["PP"][1:] == pytest.approx([PP * u[0], PP * u[1]], abs=0.02 * PP)
        avisos = [d.mensagem for d in snap.diagnosticos if d.codigo == "K9-ESCADA-ESPECIAL"]
        assert len(avisos) == 1 and "elementos finitos" in avisos[0]


def _nodais(snap):
    return [c for c in snap.cargas_nodais if c.origem[0].elemento_id == "E1"]


def _reacoes_do_portico(proj, ed, caso="PP"):
    """(F, M em volta da origem) que as fundações devolvem no caso, com as grelhas transferidas ao pórtico."""
    p = cg.carregar_portico(proj, ed, portico.gerar(proj, ed))
    t = tr.transferir_edificio(proj, ed, p, isolar=False)
    r = ss.resolver_snapshot(t.portico, caso)
    F, M = [0.0] * 3, [0.0] * 3
    for no, v in r.reacoes.items():
        n = t.portico.no(no)
        F = [a + b for a, b in zip(F, v[:3])]
        M = [a + b for a, b in zip(M, (v[3] + n.y * v[2] - n.z * v[1], v[4] + n.z * v[0] - n.x * v[2],
                                       v[5] + n.x * v[1] - n.y * v[0]))]
    return F, M


@pytest.mark.parametrize("empuxo", ["Sim", "Não"])
def test_fundacoes_em_equilibrio_com_o_peso_da_escada(empuxo):
    """O corpo livre do edifício: com a escada, as fundações devolvem a mais só o peso dela, no centro de gravidade do
    peso. Pela simetria a 45° o centro fica no eixo que passa pelo canto do patamar: x − 1,62 = 1,38 − y, isto é
    x + y = 3,00. À mão, no eixo do primeiro lance (x de 0 a 1,12): lance 0,12 × 1,12 × 1,179247642 + 1,12 × 0,175 / 2
    = 0,256490883 m³ em x = 0,56 (os degraus são iguais: também no meio); patamar 0,12 m³ em x = 1,62; segundo lance
    0,256490883 m³ em x = 1,62. x = (0,256490883 × 0,56 + 0,376490883 × 1,62) / 0,632981766 = 1,190480 m; y = 1,809520.
    Com o critério «Não» o empuxo × desnível falta na conta: as fundações ficam sem o momento dele."""
    com, sem = _caso(), _caso()
    sem[2].escadas.clear()
    for proj, ed, *_r in (com, sem):
        proj.criterios.append(Criterio("escadas_empuxo_no_portico", empuxo, "edifício", ed.id))
    (F1, M1), (F0, M0) = _reacoes_do_portico(*com[:2]), _reacoes_do_portico(*sem[:2])
    F, M = [a - b for a, b in zip(F1, F0)], [a - b for a, b in zip(M1, M0)]
    assert F == pytest.approx([0.0, 0.0, PP], abs=2e-3)
    x, y = 1.190480, 1.809520
    esperado = [PP * y, -PP * x, 0.0]
    if empuxo == "Sim":
        assert M == pytest.approx(esperado, abs=2e-3 * PP)
    else:
        assert max(abs(a - b) for a, b in zip(M, esperado)) > 0.05 * PP


def test_empuxo_no_portico():
    """O empuxo das duas pontas vai aos nós da cota de cada uma e soma zero. Pela simetria no eixo a 45° (o x de uma ponta
    troca com o y da outra), as duas pontas empurram o mesmo tanto."""
    proj, ed, _tipo, e1 = _caso()
    snap = cg.carregar_portico(proj, ed, portico.gerar(proj, ed))
    cargas = [c for c in _nodais(snap) if c.caso == "PP"]
    assert cargas and sum(c.forca[0] for c in cargas) == pytest.approx(0.0, abs=1e-5)
    assert sum(c.forca[1] for c in cargas) == pytest.approx(0.0, abs=1e-5) and all(c.forca[2] == 0 for c in cargas)
    r = nm.reacoes(e1)["PP"]
    assert r["pé"].forca[0] < -0.1                                         # a escada empurra a viga do pé para trás
    assert r["pé"].forca[0] == pytest.approx(-r["topo"].forca[0], abs=1e-6)
    assert abs(r["pé"].forca[0]) == pytest.approx(abs(r["topo"].forca[1]), rel=0.01)
    nos = {n.id: n for n in snap.nos}
    for ponta, z in (("pé", 1.60), ("topo", 3.00)):                        # cada ponta nos nós da cota dela
        aqui = [c for c in cargas if abs(nos[c.no].z - z) < 0.06]
        assert sum(c.forca[0] for c in aqui) == pytest.approx(PP * r[ponta].forca[0], abs=1e-4)
        assert sum(c.forca[1] for c in aqui) == pytest.approx(PP * r[ponta].forca[1], abs=1e-4)
        (a, b), _z = eg.pontas(e1)[ponta]
        x, y = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
        mz = sum(c.momento[2] + nos[c.no].x * c.forca[1] - nos[c.no].y * c.forca[0] for c in aqui)
        f = r[ponta].forca
        assert mz == pytest.approx(PP * (r[ponta].momento[2] + x * f[1] - y * f[0]), abs=1e-3)


def test_nucleo_sem_ligacao_nao_recebe_o_empuxo():
    """Outro núcleo a 26 m com viga no mesmo nível auxiliar e nada entre os dois nessa cota: o empuxo do pé fica inteiro nos
    pilares da escada (P1 e P3), como sem ele. Uma laje no nível ligando os dois volta a repartir."""
    proj, ed, tipo, _e1 = _caso()
    for n, y in (("P5", 0.0), ("P6", 3.0)):
        p = el.Pilar(n, id=n, x=30.0, y=y, nasce_pavimento_id=ed.pavimentos[0].id, morre_pavimento_id=ed.pavimentos[0].id)
        el.converter_pilar_antigo(ed, p)
        el.sincronizar_lances(ed, p)
        ed.pilares.append(p)
    tipo.vigas.append(el.Viga("VE9", id="VE9", b=0.20, h=0.35, pontos=[(30.0, 0.0), (30.0, 3.0)], nivel_auxiliar=1))

    def fx_no_pe():
        snap = cg.carregar_portico(proj, ed, portico.gerar(proj, ed))
        nos = {n.id: n for n in snap.nos}
        q = [(nos[c.no].x, c.forca[0]) for c in _nodais(snap) if c.caso == "PP" and abs(nos[c.no].z - 1.60) < 0.06]
        return sum(f for x, f in q if x < 5), sum(f for x, f in q if x > 5)
    inteiro = PP * nm.reacoes(_em_l())["PP"]["pé"].forca[0]
    assert fx_no_pe() == pytest.approx((inteiro, 0.0), abs=1e-4)
    tipo.lajes.append(el.Laje("L9", contorno=[(0.0, 0.0), (30.0, 0.0), (30.0, 3.0), (0.0, 3.0)], nivel_auxiliar=1))
    perto, longe = fx_no_pe()
    assert longe != pytest.approx(0.0, abs=0.1) and perto + longe == pytest.approx(inteiro, abs=1e-4)


def test_pe_em_laje_parte_dos_nos_da_laje():
    """O pé chega numa laje do nível, ligada a P5/P6 em x = −3 pela viga dela; a VE1, a 0,60 m do pé e de outro núcleo, fica
    fora da laje: o empuxo vai inteiro a P5/P6. Sem viga, pilar ou outra ligação sob a laje, nada recebe e o aviso sai."""
    proj, ed, tipo, _e1 = _caso(pontos=[(-0.6, 1.38), (1.0, 1.38)])
    for n, y in (("P5", 0.0), ("P6", 3.0)):
        p = el.Pilar(n, id=n, x=-3.0, y=y, nasce_pavimento_id=ed.pavimentos[0].id, morre_pavimento_id=ed.pavimentos[0].id)
        el.converter_pilar_antigo(ed, p)
        el.sincronizar_lances(ed, p)
        ed.pilares.append(p)
    viga = el.Viga("VP", id="VP", b=0.20, h=0.35, pontos=[(-3.0, 0.0), (-3.0, 3.0)], nivel_auxiliar=1)
    tipo.vigas.append(viga)
    tipo.lajes.append(el.Laje("LP", contorno=[(-3.0, 0.0), (-0.4, 0.0), (-0.4, 3.0), (-3.0, 3.0)], nivel_auxiliar=1))

    def do_pe():
        snap = cg.carregar_portico(proj, ed, portico.gerar(proj, ed))
        nos = {n.id: n for n in snap.nos}
        return ([(nos[c.no].x, c.forca[0]) for c in _nodais(snap) if c.caso == "PP" and abs(nos[c.no].z - 1.60) < 0.06],
                [d.mensagem for d in snap.diagnosticos if d.codigo == "K9-ESCADA-EMPUXO"])
    q, avisos = do_pe()
    assert {x for x, _f in q} == {-3.0} and avisos == []
    assert sum(f for _x, f in q) == pytest.approx(PP * nm.reacoes(_em_l())["PP"]["pé"].forca[0], abs=1e-4)
    tipo.lajes[-1].contorno = [(-2.0, 0.5), (-0.4, 0.5), (-0.4, 2.5), (-2.0, 2.5)]
    q, avisos = do_pe()
    assert q == [] and len(avisos) == 1 and "ligado ao pé" in avisos[0]


def test_pe_na_fundacao_avisa_o_empuxo():
    """Do piso da fundação ao Tipo: o empuxo do pé não tem nó no pórtico e sai no aviso, igual ao do topo que entra."""
    proj, ed, _tipo, e1 = _caso(tipo="Em U", desnivel_inicio=3.0, espelho=0.1875)
    snap = cg.carregar_portico(proj, ed, portico.gerar(proj, ed))
    (aviso,) = [d.mensagem for d in snap.diagnosticos if d.codigo == "K9-ESCADA-EMPUXO"]
    fx = sum(c.forca[0] for c in _nodais(snap) if c.caso == "PP")
    fy = sum(c.forca[1] for c in _nodais(snap) if c.caso == "PP")
    assert "fundação" in aviso and f"PP {math.hypot(fx, fy):.2f} kN".replace(".", ",") in aviso


def test_escada_na_piscina_pela_area_dela():
    """Em L, 8 degraus: 3,24 m² à mão, sem depender da distância do clique da direção; a helicoidal é recusada."""
    from estructo.piscinas import analise as pa
    from estructo.piscinas import modelo as pm
    for longe in (0.3, 3.0):
        assert pa.area_poligono(pm._projecao_escada(_em_l(pontos=[(0.0, 1.38), (longe, 1.38)]))) == pytest.approx(3.24)
    from test_piscina_ps3_modelo import _edificio
    e, pav, pis = _edificio(escada=True)
    pav.escadas[0].tipo = "Helicoidal"
    with pytest.raises(pa.PiscinaInvalida, match="helicoidal"):
        pm.entrada_da_piscina(e, pav, pis, malha=0.3)


def test_espelhar_troca_o_giro_da_excecao():
    _p, ed, tipo, e1 = _caso()
    e1.excecoes = {"2": {"giro": "Direita"}}
    cmd.aplicar(ed, cmd.espelhar(ed, ["E1"], (2.0, 0.0), (2.0, 1.0), apagar_originais=True))
    (r,) = tipo.escadas
    assert r.giro == "Direita" and r.excecoes == {"2": {"giro": "Esquerda"}}


def test_empuxo_desligado_pelo_criterio():
    proj, ed, _tipo, _e1 = _caso()
    proj.criterios.append(Criterio("escadas_empuxo_no_portico", "Não", "edifício", ed.id))
    assert not _nodais(cg.carregar_portico(proj, ed, portico.gerar(proj, ed)))


# --- lançamento -----------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("tipo, topo", [("Em L", (3.1, 3.4)), ("Em L", (3.1, -3.4)), ("Em U", (0.3, 1.6)),
                                        ("Helicoidal", (2.0, 2.5)), ("Helicoidal", (-1.0, -3.0))])
def test_lancamento_pelos_cliques(tipo, topo):
    """A chegada cai no clique: exata na helicoidal, a até meio piso em cada direção em L e a até um piso em U. O giro sai do lado
    dela, também com a escada girada em planta."""
    for rumo in (0.0, 0.7, 2.5):
        def gira(p):
            return (5 + p[0] * math.cos(rumo) - p[1] * math.sin(rumo), 7 + p[0] * math.sin(rumo) + p[1] * math.cos(rumo))
        pe, alvo, direcao = gira((0, 0)), gira(topo), gira((2, 0))
        campos = eg.campos_pelos_cliques(tipo, 3.0, pe, alvo, direcao, 1.0, LIM)
        e = el.Escada("E", tipo=tipo, pontos=[pe, direcao], desnivel_inicio=3.0, desnivel_fim=0.0, **campos)
        assert eg.problemas(e) == [] and e.giro == ("Esquerda" if topo[1] > 0 else "Direita")
        a, b = eg.pontas(e)["topo"][0]
        longe = math.dist(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), alvo)
        assert longe <= {"Helicoidal": 0.0, "Em L": e.piso / 2 * math.sqrt(2), "Em U": e.piso}[tipo] + 1e-6


def test_cliques_impossiveis_dizem_o_motivo():
    for tipo, topo in (("Em L", (0.3, 3)), ("Em U", (0, 0.5)), ("Helicoidal", (3, 0))):
        with pytest.raises(ValueError, match="chegada"):
            eg.campos_pelos_cliques(tipo, 3.0, (0, 0), topo, (1, 0), 1.0, LIM)


def test_lancamento_entre_niveis_como_a_reta():
    _p, ed, tipo, _e = _caso()
    fund = ed.pavimentos[0]
    campos = esc.campos_do_lancamento(ed, N(fund.id, 0.0), N(tipo.id, 0.0), (0.5, 0.6), (3.0, 2.6), (), None, "Em L", (1.5, 0.6), 0.9)
    e = el.Escada("E2", tipo="Em L", **{k: v for k, v in campos.items() if k != "pavimento"})
    assert campos["pavimento"] == tipo.id and eg.problemas(e) == []
    assert esc.numero_de_espelhos(e) * e.espelho == pytest.approx(3.0) and e.largura == 0.9


def test_abrir_e_salvar(tmp_path):
    from estructo.modelo import arquivo
    proj, _ed, _tipo, e1 = _caso(tipo="Helicoidal", raio=1.40, giro="Direita")
    arquivo.salvar(proj, tmp_path / "a.estructo")
    outro = arquivo.abrir(tmp_path / "a.estructo")
    (lida,) = outro.edificios[0].pavimentos[1].escadas
    assert (lida.tipo, lida.raio, lida.giro) == (e1.tipo, 1.40, "Direita")


def test_dados_da_janela_saem_do_modelo():
    e = _em_l(cargas=[el.CargaAplicada("Permanente", 1.0, "revestimento"), el.CargaAplicada("Variável", 3.0, "uso")],
              apoios=[el.ApoioEscada("Viga", "VE1", "Início", "Engastada")])
    d = nm.do_modelo(e, *nm.cargas_por_area(e), fck=30.0)
    assert (d.revestimento, d.acidental, d.fck, d.degraus, d.degraus_2) == (1.0, 3.0, 30.0, 4, 4)
    assert (d.apoio_pe, d.apoio_topo, d.patamar_apoiado) == ("Engastado", "Apoiado", False)


def test_mcp_cria_a_escada_em_l():
    from estructo.aplicacao import catalogo
    _p, ed, tipo, _e = _caso()
    base = {"pavimento_id": tipo.id, "pe": [0.5, 0.6], "topo": [3.0, 2.6]}
    with pytest.raises(cmd.ComandoRecusado, match="direcao"):
        catalogo.criar_escada(ed, **base, tipo="Em L")
    cmd.aplicar(ed, catalogo.criar_escada(ed, **base, tipo="Em L", direcao=[1.5, 0.6], largura=0.9))
    nova = tipo.escadas[-1]
    assert (nova.tipo, nova.largura, nova.giro) == ("Em L", 0.9, "Esquerda") and eg.problemas(nova) == []


# --- torção do balanço (corrigida junto) e ida --------------------------------------------------------------------------
def test_momento_da_escada_na_viga_chega_ao_portico():
    """A grelha e o pórtico recebem o mesmo momento da escada: é o que faltava também para a torção do balanço (K.9b2),
    que parava na grelha. Balanço de 1,20 m com a viga na borda: braço 0,60 + 0,10 = 0,70 m, metade do revestimento
    (1,0 × 2,40 × 1,20 / 2 = 1,44 kN; em projeção) × 0,70 = 1,008 kN·m em cada ponta."""
    proj, ed, tipo, _e1 = _caso()
    tipo.vigas.append(el.Viga("V3", id="V3", b=0.20, h=0.50, pontos=[(4.0, 0.0), (4.0, 3.0)]))
    proj.criterios.append(Criterio("cargas_area_escada", "Projeção horizontal", "edifício", ed.id))
    tipo.escadas[:] = [el.Escada("E1", id="E1", tipo="Balanço", pontos=[(0.0, 1.5), (4.0, 1.5)], largura=1.20, espessura=0.10,
                                 espelho=0.175, piso=4 / 7, desnivel_inicio=1.40, desnivel_fim=0.0, viga_b=0.20, viga_h=0.40,
                                 lado_viga="Esquerdo", cargas=[el.CargaAplicada("Permanente", 0.6, "revestimento")])]
    p = cg.carregar_portico(proj, ed, portico.gerar(proj, ed))
    t = tr.transferir_edificio(proj, ed, p, isolar=False)
    soma = sum(c.momento[0] for c in t.portico.cargas_concentradas
               if c.caso == "Permanente" and c.origem[0].elemento_id == "E1" and not any(c.forca))
    assert abs(soma) == pytest.approx(0.6 * 4.0 * 1.20 * 0.70, rel=1e-6)          # 2,016 kN·m, meio em cada ponta
    for entrada, saida in t.balanco.values():
        assert saida == pytest.approx(entrada, abs=1e-6)


def test_ida_leva_a_reacao_vertical_de_cada_apoio():
    from estructo.tqs import ida
    _p, ed, _tipo, _e1 = _caso()
    pac = ida.pacote(ed)
    cargas = [(v["nome"], c) for pl in pac["plantas"] for v in pl["vigas"] for c in v["cargas"] if c.get("escada") == "E1"]
    assert {n for n, _c in cargas} == {"VE1", "V2"}
    for _n, c in cargas:                                                 # tf/m na largura de 1,00 m
        assert c["caso"] == "G" and c["valor"] == pytest.approx((PP + REV) / 2 / 9.80665, rel=2e-3)
    assert any("em L" in a and "empuxo" in a for a in pac["avisos"])


# --- tela -----------------------------------------------------------------------------------------------------------
from tests.test_lancamento import janela_planta  # noqa: E402,F401


def test_fluxo_de_lancamento_com_a_direcao(janela_planta):  # noqa: F811
    """Janela: com «Em L» aparece a largura; cliques no pé (V5, x = 4,50), na chegada e na direção. No meio do caminho nada é
    lançado; no fim a escada nasce com o apoio do pé, vira para o lado da chegada e desfaz num passo só."""
    from PySide6.QtCore import QPointF
    janela, planta, _ed, tipo = janela_planta
    assert janela.iniciar_escada()
    d = janela._dialogo_escada
    assert not d.form.isRowVisible(d.campo_largura) and "direção em que ela parte" not in d.nota.text()
    d.campo_tipo.definir_valor("Em L")
    assert d.form.isRowVisible(d.campo_largura) and "direção em que ela parte" in d.nota.text()
    d.campo_largura.setValue(1.0)
    d._aplicar()
    planta.ponto_escolhido((4.55, 2.2))
    planta.botao_direito(QPointF(0.0, 0.0))
    planta.ponto_escolhido((7.3, 5.0))
    assert tipo.escadas == [] and "direção" in janela.statusBar().currentMessage()
    planta.ponto_escolhido((6.0, 2.2))
    (e1,) = tipo.escadas
    assert (e1.tipo, e1.largura, e1.giro) == ("Em L", 1.0, "Esquerda") and e1.pontos[0] == pytest.approx((4.5, 2.2))
    assert eg.problemas(e1) == [] and e1.apoios[0].extremo == "Início"
    a, b = eg.pontas(e1)["topo"][0]
    assert math.dist(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), (7.3, 5.0)) <= e1.piso
    assert "lançada" in janela.statusBar().currentMessage() and planta.fluxo_escada is None
    janela.pilha_desfazer.undo()
    assert tipo.escadas == []


def test_painel_mostra_so_o_que_o_tipo_usa(qtbot):
    from estructo_ui.inspector import Inspector
    from estructo_ui.janelas import elementos as jel
    _p, ed, tipo, e1 = _caso()
    insp = Inspector()
    qtbot.addWidget(insp)
    insp.mostrar(jel.DESCRICAO_ESCADA, [jel.AtributosEscada(e1, tipo, ed)], "E1")
    novos = {"giro", "degraus_lance1", "vao_central", "raio"}
    for nome, usa in (("Em L", {"giro", "degraus_lance1"}), ("Em U", {"giro", "degraus_lance1", "vao_central"}),
                      ("Helicoidal", {"giro", "raio"}), ("Lisa", set())):
        ocultos = jel.AtributosEscada.ocultos_para({"tipo": nome})
        assert novos - ocultos == usa and ("ajuste_piso" in ocultos) == bool(usa)
        assert ("patamar_comprimento" in ocultos) == (nome in ("Em L", "Helicoidal"))
    camada = {"tipo": "Em L", "camada_pe": 0.05, "camada_topo": 0.0}         # herdada da reta: aparece para ser zerada
    ocultos = jel.AtributosEscada.ocultos_para(camada)
    assert "camada_pe" not in ocultos and "camada_topo" in ocultos
    assert {"vao_central", "raio"} <= insp.ocultos and "giro" not in insp.ocultos


def test_janela_das_especiais_abre_com_a_escada_do_modelo(janela_planta):  # noqa: F811
    janela, planta, _ed, tipo = janela_planta
    e1 = _em_l(tipo="Em U", pontos=[(5.0, 2.0), (6.0, 2.0)], desnivel_inicio=2.88, espelho=0.18, piso=0.2837, vao_central=0.15,
               patamar_comprimento=1.1)
    tipo.escadas.append(e1)
    from estructo.cargas.somatorios import escada_na_area_inclinada
    d = nm.do_modelo(e1, *nm.cargas_por_area(e1, escada_na_area_inclinada(janela.projeto, _ed)),
                     fck=float(_ed.fck_do_pavimento(tipo)))
    janela._abrir_escada_que_gira(_ed, tipo, e1)
    j = janela._escadas_especiais
    try:
        assert "E1" in j.windowTitle() and "copiada do modelo" in j.info.texto.text()
        lidos = j.dados()
        for campo in ("tipo", "largura", "espessura", "piso", "espelho", "degraus", "degraus_2", "patamar", "vao_central",
                      "acidental", "fck", "apoio_pe", "apoio_topo", "patamar_apoiado"):
            assert getattr(lidos, campo) == pytest.approx(getattr(d, campo)) if not isinstance(getattr(d, campo), str) \
                else getattr(lidos, campo) == getattr(d, campo), campo
        assert lidos.revestimento == pytest.approx(d.revestimento, rel=1e-3)
    finally:
        j.close()
