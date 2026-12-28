"""D-3890, D-3891, D-3892 e D-3893 (VI.11j4): a face da laje num pilar girado em que duas vigas se apoiam em pontos diferentes.

Caso com a geometria do P7 da OBRA-6 (FOR0004M.GRE do TQS V25, só no material privado): pilar 19 × 40 a 0,4747 rad com centro em
(1,95; 0,93); a V5 passa pelo centro e a V6 acaba nele em (1,8915; 1,0451), 13 cm adiante. A linha da malha y = 1,121 corta o pilar
e cruza o eixo da V5 já fora dele. Contas à mão, com c = cos 0,4747 = 0,88944 e s = sen 0,4747 = 0,45707:
- o canto de cima do pilar, u = −0,095 e v = 0,20: x = 1,95 − 0,095·c − 0,20·s = 1,7741, y = 0,93 − 0,095·s + 0,20·c = 1,0645; o
  outro, u = 0,095: (1,9431; 1,1513). Na face v = 0,20, y = 1,121 dá u = (0,191 − 0,20·c)/s = 0,0287 e x = 1,95 + 0,0287·c − 0,20·s = 1,8841;
  na face u = 0,095, v = (0,191 − 0,095·s)/c = 0,1659 e x = 1,95 + 0,095·c − 0,1659·s = 1,9587;
- o eixo da V5, de (3,973; −3) a (−0,143; 5), em y = 1,121: x = 3,973 − 4,116·4,121/8 = 1,8527, a 3,1 cm da face (menos que os 5 cm
  da distância mínima);
- da linha aos apoios: 1,121 − 1,0451 = 0,076 m ao da V6; 1,121 − 0,93 = 0,191 m ao da V5 (centro). O RIGID vai ao da V6 (nó 461 do
  TQS), e não ao do centro (466)."""
import math

import pytest

from estructo import criterios as cr
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.modelo.formas_nervura import FormaNervura
from tests.test_grelha_pavimento import _caso, _gerar, _pilar

Y, X_ENTRA, X_SAI, X_V5 = 1.121, 1.8841, 1.9587, 1.8527
CENTRO, APOIO_V6 = (1.95, 0.93), (1.8915, 1.0451)
LADOS = ((-3.0, -3.0), (5.0, -3.0), (5.0, 5.0), (-3.0, 5.0))


def _girado(modelo="IV", **criterios):
    ed = Edificio("Girado", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                       Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    ed.modelo_estrutural = modelo
    proj = Projeto(edificios=[ed])
    fund, cob = ed.pavimentos
    for i, q in enumerate(LADOS, start=1):
        _pilar(ed, f"P{i}", *q, fund, fund)
    _pilar(ed, "P7", *CENTRO, fund, fund, b=0.19, h=0.40, angulo=0.4747)
    for nome, b, pts in (("V1", 0.20, LADOS[:2]), ("V2", 0.20, LADOS[2:]), ("V3", 0.20, (LADOS[0], LADOS[3])), ("V4", 0.20, LADOS[1:3]),
                         ("V5", 0.19, ((3.973, -3.0), (-0.143, 5.0))), ("V6", 0.14, ((-3.0, -1.4687), APOIO_V6))):
        cob.vigas.append(el.Viga(nome, b=b, h=0.65, pontos=list(pts)))
    cob.lajes.append(el.Laje("L1", tipo="Maciça", contorno=list(LADOS), espessura=0.12))
    for chave, valor in {"grelha_espacamento_macica": 0.5, "grelha_origem_y": Y - 1.0, **criterios}.items():
        proj.criterios.append(Criterio(chave, valor, "edifício", ed.id))
    return proj, ed, cob


def _rigidos_da_linha(s):
    """x da face → ponto do apoio a que o RIGID dela vai, na linha y = 1,121."""
    saida = {}
    for b in s.barras:
        if b.tipo == "elo_rigido" and b.origem[0].motivo.startswith("malha_x_pilar"):
            face, apoio = sorted((s.no(b.no_i), s.no(b.no_j)), key=lambda n: abs(n.y - Y))
            if abs(face.y - Y) < 1e-6:
                saida[round(face.x, 3)] = (apoio.x, apoio.y)
    return saida


def _nos_da_linha(s):
    ids = {n for b in s.barras if b.tipo == "grelha_laje" for n in (b.no_i, b.no_j)}
    return sorted(s.no(n).x for n in ids if abs(s.no(n).y - Y) < 1e-6 and 1.6 < s.no(n).x < 2.2)


@pytest.mark.parametrize("criterios, apoio", [({}, APOIO_V6), ({"grelha_face_no_apoio_mais_perto": 0.0}, CENTRO)])
def test_face_da_laje_vai_ao_apoio_mais_perto_da_linha(criterios, apoio):
    proj, ed, cob = _girado(**criterios)
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    rigidos = _rigidos_da_linha(s)
    assert sorted(rigidos) == pytest.approx([X_ENTRA, X_SAI], abs=6e-4)
    for p in rigidos.values():
        assert math.dist(p, apoio) < 3e-3


@pytest.mark.parametrize("ligado", [1.0, 0.0])
def test_linha_passa_sem_no_pela_viga_junto_da_face(ligado):
    """D-3891: a barra vai direto até a ponta de 1 cm da face; sem o critério há um nó no eixo da V5."""
    proj, ed, cob = _girado(grelha_linha_passa_viga_junto_do_pilar=ligado)
    xs = _nos_da_linha(_gerar(proj, ed, cob))
    assert any(abs(x - X_V5) < 1e-3 for x in xs) == (not ligado)
    if ligado:
        assert xs == pytest.approx([X_ENTRA - 0.01, X_ENTRA, X_SAI, X_SAI + 0.01], abs=6e-4)


@pytest.mark.parametrize("espacamento, face", [(0.50, (2.0, 1.0)), (0.35, (2.1, 1.05))])
def test_pilar_a_45_graus_com_o_cruzamento_no_meio_da_face(espacamento, face):
    """D-3892: pilar 20 × 60 a 45° com um cruzamento da malha no meio do lado comprido. As duas linhas chegam ao mesmo nó; a mola
    da primeira ficava sem o nó e a grelha caía com `KeyError`. A 45° as duas cortam o pilar em 0,20·√2 = 0,283 m."""
    proj, ed, cob, _laje = _caso(espacamento=espacamento)
    fund, r = ed.pavimentos[0], math.sqrt(0.5)
    x, y = face[0] - 0.10 * r, face[1] - 0.10 * r
    _pilar(ed, "PG", x, y, fund, fund, b=0.20, h=0.60, angulo=math.pi / 4)
    cob.vigas.append(el.Viga("V5", b=0.12, h=0.50, pontos=[(4.0, y), (x, y)]))
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    nos = {n.id for n in s.nos}
    assert all(v.no in nos for v in s.vinculos) and all({b.no_i, b.no_j} <= nos for b in s.barras)


@pytest.mark.parametrize("ligado", [1.0, 0.0])
def test_apoio_fora_do_centro_tem_no_proprio_no_modelo_vi(ligado):
    """D-3893: no superelemento do TQS o apoio da V6 é o nó 461, com os RIGID da linha y = 1,121 e a P1 da viga (3553) até o pilar;
    sem o critério as faces iam ao nó do centro."""
    from estructo.analitico import grelha, modelo_vi, portico

    proj, ed, cob = _girado("VI", portico_vi_no_do_apoio_fora_do_centro=ligado)
    pav, oc, nv = next(k for k in grelha.grelhas_da_transferencia(ed) if k[0] == cob.id)
    g = grelha.gerar(proj, ed, pav, oc, nv)
    vi = modelo_vi.incorporar_lajes(proj, ed, portico.gerar(proj, ed), grelhas=[(pav, oc, nv, g)], mapas={})
    nos, v6 = {n.id: n for n in vi.nos}, next(v.id for v in cob.vigas if v.nome == "V6")
    faces = {k for k, n in nos.items() if abs(n.y - Y) < 1e-6 and min(abs(n.x - X_ENTRA), abs(n.x - X_SAI)) < 1e-3}
    outros = {b.no_j if b.no_i in faces else b.no_i for b in vi.barras if b.tipo == "elo_rigido" and {b.no_i, b.no_j} & faces}
    da_v6 = {n for b in vi.barras if b.tipo == "portico" and b.origem[0].elemento_id == v6 and b.origem[0].motivo == "trecho_viga"
             for n in (b.no_i, b.no_j)}
    assert len(faces) == 2 and len(outros) == 1
    do_pilar = {n for b in vi.barras if b.tipo == "portico" and b.origem[0].motivo == "lance_pilar" for n in (b.no_i, b.no_j)}
    assert (outros <= da_v6 - do_pilar) == bool(ligado)
    p1 = [b for b in vi.barras if b.origem[0].motivo == "vi_viga_p1_central" and outros & {b.no_i, b.no_j}]
    assert len(p1) == (1 if ligado else 0)

def test_criterios_desligados_guardam_a_ligacao_de_antes():
    """Com os critérios em 0, a face que a linha alcança depois do eixo da viga (D-2405) guarda a ligação própria mesmo que outra linha chegue
    ao mesmo canto: é ela que dá à viga o nó central no Modelo VI (D-2406)."""
    from estructo.analitico import grelha

    ed = Edificio("Canto", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    ed.modelo_estrutural = "VI"
    proj, (fund, cob) = Projeto(edificios=[ed]), ed.pavimentos
    borda = [(0.0, 0.0), (8.0, 0.0), (8.0, 4.909), (0.0, 6.109)]
    for i, q in enumerate(borda, start=1):
        _pilar(ed, f"P{i}", *q, fund, fund)
    _pilar(ed, "P5", 3.139, 2.755, fund, fund, b=0.30, h=0.30, angulo=math.pi / 6)
    for i, (b, pts) in enumerate([*((0.2, [borda[k], borda[(k + 1) % 4]]) for k in range(4)), (0.3, [(0.0, 1.140), (3.139, 2.755)]),
                                  (0.3, [(6.003, 5.209), (3.087, 2.807)])], start=1):
        cob.vigas.append(el.Viga(f"V{i}", b=b, h=0.50, pontos=pts))
    cob.lajes.append(el.Laje("L1", tipo="Maciça", contorno=borda, espessura=0.12))
    for chave, valor in (("grelha_espacamento_macica", 0.3), ("grelha_origem_y", 0.127), ("grelha_face_no_apoio_mais_perto", 0.0),
                         ("grelha_linha_passa_viga_junto_do_pilar", 0.0), ("grelha_cruzamento_dentro_da_viga", 0.0)):
        proj.criterios.append(Criterio(chave, valor, "edifício", ed.id))
    s = grelha.gerar(proj, ed, cob.id)
    motivos = [b.origem[0].motivo for b in s.barras if b.tipo == "elo_rigido"]
    assert motivos.count(grelha.MOTIVO_ATE_PILAR) == 1


def _edificio(borda, pilar, vigas, contorno=None, trelicada=None, b_topo=0.20, **criterios):
    """Vigas no `borda` com pilares de canto 20 × 20, um pilar girado (x, y, b, h, ângulo) e laje maciça de 12 cm no
    `contorno`, ou treliçada de 16 cm com as vigotas no ângulo `trelicada` (graus)."""
    ed = Edificio("Quina", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    proj, (fund, cob) = Projeto(edificios=[ed]), ed.pavimentos
    x, y, b, h, angulo = pilar
    for i, q in enumerate(borda, start=1):
        if math.dist(q, (x, y)) > 0.1:                       # o girado pode ser o do canto
            _pilar(ed, f"P{i}", *q, fund, fund)
    _pilar(ed, "P5", x, y, fund, fund, b=b, h=h, angulo=angulo)
    for i, (larg, pts) in enumerate([*((b_topo if k == 2 else 0.20, [borda[k], borda[(k + 1) % 4]]) for k in range(4)), *vigas], start=1):
        cob.vigas.append(el.Viga(f"V{i}", b=larg, h=0.50, pontos=pts))
    if trelicada is None:
        cob.lajes.append(el.Laje("L1", tipo="Maciça", contorno=contorno or borda, espessura=0.12))
    else:
        nervura = el.NervuraLaje(FormaNervura("T", "t", "unidirecional", 0.12, 0.42, 0.33, 0.33, 0, 0, 0), 0.04, trelicada, 0.0)
        cob.lajes.append(el.Laje("L1", tipo="Treliçada", contorno=contorno or borda, espessura=0.16, nervura=nervura))
    for chave, valor in criterios.items():
        proj.criterios.append(Criterio(chave, valor, "edifício", ed.id))
    return proj, ed, cob


@pytest.mark.parametrize("recuo, origem", [(0.12, 0.20), (0.10, 0.18)])
def test_linha_que_so_raspa_a_quina_do_pilar_nao_apoia_nele(recuo, origem):
    """D-3891: a linha que corta menos de 1 cm do pilar 20 × 40 girado segue com o nó na viga, como sem o critério. Com a mola e as pontas de
    1 cm num trecho de 5 a 9 mm a grelha não resolvia. As menores cordas com a regra no TQS são de 1,1 e 1,5 cm (P101 e P202 da OBRA-6)."""
    from estructo.analitico import grelha

    borda, laje = [(0.0, 0.0), (6.0, 0.0), (6.0, 5.0), (0.0, 5.0)], [(0.0, 0.0), (7.2, 0.0), (7.2, 5.0), (0.0, 5.0)]
    malhas = []
    for ligado in (1.0, 0.0):
        proj, _ed, cob = _edificio(borda, (6.0 - recuo, 2.5, 0.20, 0.40, 0.4), (), laje, grelha_espacamento_macica=0.42,
                                   grelha_origem_y=origem, grelha_linha_passa_viga_junto_do_pilar=ligado)
        s = grelha.gerar(proj, _ed, cob.id)
        assert not s.erros and "K3-G11-SEM-REGRA" not in {d.codigo for d in s.diagnosticos}
        nos = {n.id: (round(n.x, 6), round(n.y, 6)) for n in s.nos}
        malhas.append(sorted((b.tipo, *sorted((nos[b.no_i], nos[b.no_j]))) for b in s.barras))
    assert malhas[0] == malhas[1]


BALANCO = [(0.0, 0.0), (9.2, 0.0), (9.2, 7.88), (0.0, 7.88)]


@pytest.mark.parametrize("borda, pilar, vigas, contorno, angulo, origem", [
    # há laje livre do pilar ao eixo da V5 (a linha x = 3,57 corta 3,8 cm dele a 0,62 m do eixo): a face não leva outra mola
    ([(0.0, 0.0), (8.0, 0.0), (8.0, 6.843), (0.0, 6.843)], (3.35, 3.331, 0.20, 0.60, math.pi / 6), ((0.30, [(4.223, 0.0), (3.35, 3.331)]),), None,
     90.0, 0.02),
    # do outro lado do pilar a linha y = 7,77 corre dentro da V3: a faixa do balanço guarda o nó na V2
    ([(0.0, 0.0), (8.0, 0.0), (8.0, 7.88), (0.0, 7.88)], (8.0, 7.88, 0.20, 0.20, 0.4), (), BALANCO, 0.0, 0.291),
])
def test_linha_sem_laje_do_outro_lado_guarda_o_no_na_viga(borda, pilar, vigas, contorno, angulo, origem):
    """D-3891: a linha só passa pela viga sem nó quando tem barra de laje do outro lado. As flechas do peso próprio ficam as de antes."""
    from estructo.analitico import cargas, grelha
    from estructo.analitico.solver import snapshot as solver

    flechas = []
    for ligado in (1.0, 0.0):
        proj, ed, cob = _edificio(borda, pilar, vigas, contorno, angulo, 0.30, grelha_espacamento_macica=0.5 if contorno is None else 0.35,
                                  grelha_origem_y=origem, grelha_linha_passa_viga_junto_do_pilar=ligado)
        s = cargas.carregar_grelha(proj, ed, grelha.gerar(proj, ed, cob.id, 1), cob.id, 1)
        flechas.append(max(abs(d[2]) for d in solver.resolver_snapshot(s, "PP").deslocamentos.values()))
    assert flechas[0] == pytest.approx(flechas[1], rel=0.05)


def test_face_encostada_no_apoio_da_viga_nao_ganha_barra_de_decimos_de_milimetro():
    """D-3890: o apoio da V2 fica a 0,1 mm da face do pilar girado na linha y = 2,37. O RIGID desse tamanho deixava a matriz sem solução; a face
    vai ao apoio do pilar, como antes."""
    from estructo.analitico import cargas, grelha
    from estructo.analitico.solver import snapshot as solver

    borda, laje = [(0.0, 0.0), (6.0, 0.0), (6.0, 5.0), (0.0, 5.0)], [(0.0, 0.0), (7.2, 0.0), (7.2, 5.0), (0.0, 5.0)]
    proj, ed, cob = _edificio(borda, (5.855, 2.5, 0.20, 0.40, 0.3), (), laje, grelha_espacamento_macica=0.42, grelha_origem_y=0.27,
                              grelha_linha_passa_viga_junto_do_pilar=0.0)
    s = grelha.gerar(proj, ed, cob.id, 1)
    nos = {n.id: (n.x, n.y) for n in s.nos}
    assert min(math.dist(nos[b.no_i], nos[b.no_j]) for b in s.barras if b.tipo == "elo_rigido") > 1e-3
    solver.resolver_snapshot(cargas.carregar_grelha(proj, ed, s, cob.id, 1), "PP")


def test_criterios_desligados_guardam_o_no_central_no_modelo_vi():
    """Com os critérios em 0 a face da linha que passa do eixo da viga continua criando o nó central dela (D-2406), também quando o RIGID vai ao
    apoio de outra viga (D-3890 ligada é que o muda)."""
    from estructo.analitico import grelha, modelo_vi, portico

    borda = [(0.0, 0.0), (8.0, 0.0), (8.0, 7.854), (0.0, 7.854)]
    proj, ed, cob = _edificio(
        borda, (3.509, 3.627, 0.30, 0.30, math.pi / 6),
        ((0.19, [(1.524, 7.854), (3.4456, 3.6391)]), (0.19, [(0.0, 1.649), (3.509, 3.627)]), (0.12, [(0.0, 1.946), (3.509, 3.627)])),
        grelha_espacamento_macica=0.5, grelha_origem_y=0.05, grelha_face_no_apoio_mais_perto=0.0, grelha_linha_passa_viga_junto_do_pilar=0.0,
        portico_vi_no_do_apoio_fora_do_centro=0.0)
    ed.modelo_estrutural = "VI"
    pav, oc, nv = next(k for k in grelha.grelhas_da_transferencia(ed) if k[0] == cob.id)
    vi = modelo_vi.incorporar_lajes(proj, ed, portico.gerar(proj, ed), grelhas=[(pav, oc, nv, grelha.gerar(proj, ed, pav, oc, nv))], mapas={})
    assert sum(b.origem[0].motivo == "vi_viga_p1_central" for b in vi.barras) == 1


def test_criterios_no_catalogo_como_o_tqs_por_padrao():
    for chave in ("grelha_face_no_apoio_mais_perto", "grelha_linha_passa_viga_junto_do_pilar", "portico_vi_no_do_apoio_fora_do_centro",
                  "grelha_inercia_nervura_tabela", "grelha_nervurada_celula_inteira_na_borda", "grelha_cruzamento_dentro_da_viga",
                  "portico_mesa_nervurada_sem_vao"):
        d = cr.POR_CHAVE[chave]
        assert d.padrao == 1.0 and (d.minimo, d.maximo) == (0.0, 1.0)
