"""Catálogo de blocos até 24 estacas (Eng. Rodrigo, 22/11/2026: «todos os tipos padrão do TQS até 24»; para os sem
modelo, «faça isso»: malha uniforme fora de grade, faixas de tirante sobre as estacas em grade, gaiola em dois U).

Oráculos:
- B13 da prancha 007 do escritório (4-3-4, estacas ø60): eixos lidos do DXF (privado, só os números aqui), a 1:25
  as filas a 6,00 de papel = 150 cm = 2,5·D e a fila do meio defasada de 3,00 = 75 cm; logo filas a e, não a e·√3/2;
- SB1 do escritório (3 estacas em linha, 210 × 60, h 60, c 3, emb 5, estacas ø30 a 75, pilar 30 × 19, 1:25):
  N1 anel 204 × 54; N3 U inferior 3 ø10 reto 203; N4 11 ø6.3 C/20 estribo 52 × 49; N2 U superior 3 ø6.3 C/20
  reto 204 pernas 7. As diferenças da regra do BE25 (aprovada, D-429) para o SB1 estão na D-482 e nas tolerâncias
  abaixo;
- contagem e espaçamento: cálculo direto das coordenadas.
"""
import math

import pytest

from estructo.fundacoes.blocos import armacao as ar
from estructo.fundacoes.blocos import arranjos as an
from estructo.fundacoes.blocos import calculo as cl
from estructo.fundacoes.blocos.cargas import ELU, Combinacao
from estructo.fundacoes.blocos.contrato import Bloco, Carregamento, Esforcos, Estaca, PilarNoBloco, retangulo


# ------------------------------------------------------------------ catálogo
def test_catalogo_de_1_a_24_estacas():
    """Os tipos do TQS (critérios: 1 a 6 nomeados, «7 a 24» retangulares; prints do TQS do Eng. Rodrigo,
    22/11/2026: 12, 15, 16, 18, 20 e 24 em grade) e os do escritório (7 a 11)."""
    assert sorted(an.CATALOGO) == list(range(1, 13)) + [15, 16, 18, 20, 24]
    for n, arranjos in an.CATALOGO.items():
        for a in arranjos:
            pts = a.coordenadas(0.5, 3.0)
            assert a.n == n == len(pts) == len({(round(x, 6), round(y, 6)) for x, y in pts}), a.nome
            if n > 1:            # nenhum par abaixo do espaçamento mínimo 3·D = 1,50 m
                assert min(math.dist(p, q) for i, p in enumerate(pts) for q in pts[i + 1:]) >= 1.5 - 1e-9, a.nome


def test_4_3_4_como_o_b13_da_prancha_007():
    a = next(x for x in an.CATALOGO[11] if x.nome == "4-3-4")
    pts = a.coordenadas(0.60, 2.5)                       # e = 150 cm
    ys = sorted({round(y * 100, 6) for _x, y in pts})
    assert ys == pytest.approx([-150.0, 0.0, 150.0])     # filas a e (6,00 de papel a 1:25)
    meio = sorted(round(x * 100, 6) for x, y in pts if abs(y) < 1e-9)
    fora = sorted(round(x * 100, 6) for x, y in pts if y > 0)
    assert meio == pytest.approx([-150.0, 0.0, 150.0])
    assert fora == pytest.approx([-225.0, -75.0, 75.0, 225.0])    # defasada de 75 (3,00 de papel)


@pytest.mark.parametrize("n, nome, grade", [(8, "3-2-3", False), (11, "4-3-4", False), (12, "3 × 4", True),
                                            (15, "3 × 5", True), (16, "4 × 4", True), (18, "3 × 6", True),
                                            (20, "4 × 5", True),
                                            (24, "4 × 6", True)])
def test_grade_ou_malha_uniforme(n, nome, grade):
    a = an.CATALOGO[n][0]
    assert a.nome == nome
    b = an.bloco_padrao(a, 0.5, 2.0, 0.8, 0.8)
    assert ar.em_grade(b) is grade


def test_3_em_linha_no_catalogo():
    a = next(x for x in an.CATALOGO[3] if x.nome == "3 em linha")
    assert an.CATALOGO[3][0].nome == "Triangular"              # o padrão de 3 estacas continua o triangular
    pts = a.coordenadas(0.30, 2.5)
    assert [round(x * 100, 6) for x, _y in pts] == pytest.approx([-75.0, 0.0, 75.0])
    assert all(abs(y) < 1e-12 for _x, y in pts)


# ------------------------------------------------------------------ 3 em linha (SB1)
def _sb1():
    est = tuple(Estaca(f"E{i}", x, 0.0, 0.30) for i, x in enumerate((-0.75, 0.0, 0.75), 1))
    return Bloco("SB1", ((-1.05, -0.30), (1.05, -0.30), (1.05, 0.30), (-1.05, 0.30)), 0.60, est,
                 (PilarNoBloco("P1", 0.0, 0.0, retangulo(0.30, 0.19)),), embutimento=0.05, cobrimento=0.03)


def test_3_em_linha_no_arranjo_do_be25_e_medidas_do_sb1():
    """Regra do BE25 (D-429) no SB1. Iguais ao modelo: anel 204 × 54, reto do tirante 203, 11 estribos C/20 de altura
    49, pernas do superior 7. Diferenças (D-482): pele ø6.3 C/15 pela regra (modelo ø5 C/20, bitola fora da lista
    dos critérios), por isso o estribo sai 51 de largura (modelo 52 com a pele ø5); superior 203 (modelo 204);
    perna do tirante 49 pela regra h − emb − c − 2,5 − ø (modelo 46)."""
    nec = ar.Necessidades(as_face=1.5, faixas=(ar.Faixa("x", 0.0, 2.0),))
    arm = ar.armar_bloco(_sb1(), nec)
    p = {q.familia: q for q in arm.pecas}
    assert tuple(p["anel pele"].trechos) == (204, 54)
    assert p["faixa x"].trechos[1] == 203 and p["faixa x"].quantidade == 3 and p["faixa x"].bitola == 10.0
    assert p["faixa x"].trechos[0] == 49                                  # modelo 46 (D-482)
    assert p["superior x"].trechos[0] == 7 and p["superior x"].quantidade == 3
    assert p["superior x"].trechos[1] == pytest.approx(204, abs=1)       # modelo 204, regra 203
    e = p["estribo transversal"]
    assert (e.quantidade, e.espacamento_cm, e.trechos[1]) == (11, 20, 49)
    assert e.trechos[0] == pytest.approx(52, abs=1)                       # modelo 52 (pele ø5), regra 51


def test_3_em_linha_pelo_calculo_vai_para_o_desenho_do_be25():
    from estructo.aplicacoes import bloco_duas_estacas_desenho as b2
    from estructo.aplicacoes.blocos_do_modelo import _armar
    b = _sb1()
    r = cl.calcular_bloco(b, [Combinacao("U1", ELU, (), Carregamento("U1", {"P1": Esforcos(N=600.0)},
                                                                      com_peso_proprio=False), False)])
    assert r.erro_reacoes is None and not any(c.erro for c in r.combinacoes)
    arm = ar.armar_bloco(b, ar.necessidades(r))
    _a, desenhar = _armar(b, 4, arm)
    assert desenhar is b2.documento
    textos = [o.anotacao.texto for o in desenhar(b, arm).objetos if o.anotacao is not None]
    assert "PLANTA" in textos and "CORTE  A - A" in textos


def test_3_em_linha_fora_de_x_nao_e_be25():
    est = tuple(Estaca(f"E{i}", 0.0, y, 0.30) for i, y in enumerate((-0.75, 0.0, 0.75), 1))
    b = Bloco("B", ((-0.3, -1.05), (0.3, -1.05), (0.3, 1.05), (-0.3, 1.05)), 0.6, est,
              (PilarNoBloco("P1", 0.0, 0.0, retangulo(0.19, 0.30)),), embutimento=0.05, cobrimento=0.03)
    assert not ar.em_linha_x(b)


# ------------------------------------------------------------------ 3D
def _sem_grave(b, arm):
    from estructo.colisao import ocorrencias as oc
    from estructo.colisao.colocacao import barras_bloco
    barras, hosp, cont = barras_bloco(b, list(arm.pecas))
    return [o for o in oc.verificar(barras, hosp, cont) if o.severidade == "grave"]


@pytest.mark.parametrize("as_t", [2.0, 6.0, 12.0])
@pytest.mark.parametrize("qual", ["BE25", "SB1"])
def test_barra_de_canto_na_dobra_do_estribo(qual, as_t):
    """Antes o tirante e o superior de canto ficavam encostados nos dois ramos retos do estribo e entravam na dobra
    (pino 3ø da Tabela 9.2): eixo no máximo sobre o centro do arco, sem ocorrência grave."""
    b = _sb1()
    if qual == "BE25":
        est = (Estaca("E1", -0.50, 0.0, 0.30), Estaca("E2", 0.50, 0.0, 0.30))
        b = Bloco("BE25", ((-0.85, -0.35), (0.85, -0.35), (0.85, 0.35), (-0.85, 0.35)), 0.70, est,
                  (PilarNoBloco("P1", 0.0, 0.0, retangulo(0.40, 0.19)),), embutimento=0.05, cobrimento=0.03)
    arm = ar.armar_bloco(b, ar.Necessidades(as_face=1.5, faixas=(ar.Faixa("x", 0.0, as_t),)))
    assert _sem_grave(b, arm) == []


def _dimensionado(n, idx=0, qn=600.0, d=0.5):
    from estructo.modelo.blocos import altura_automatica
    a = an.CATALOGO[n][idx]
    pil = round(max(0.4, (n * qn / 12000.0) ** 0.5), 2)
    b0 = an.bloco_padrao(a, d, 1.0, pil, pil)
    h = altura_automatica(b0.estacas, [retangulo(pil, pil)], b0.contorno, 0.08)
    b = an.bloco_padrao(a, d, h, pil, pil)
    car = Carregamento("U1", {"P1": Esforcos(N=qn * n)}, com_peso_proprio=False)
    r = cl.calcular_bloco(b, [Combinacao("U1", ELU, (), car, False)])
    assert r.erro_reacoes is None and not any(c.erro for c in r.combinacoes)
    return b, ar.armar_bloco(b, ar.necessidades(r))


@pytest.mark.parametrize("n, idx, qn", [(8, 0, 600.0), (11, 0, 600.0), (12, 0, 1000.0), (15, 0, 600.0),
                                        (16, 0, 1000.0), (18, 0, 600.0), (20, 0, 1000.0), (24, 0, 600.0),
                                        (9, 0, 2000.0)])
def test_catalogo_dimensionado_sem_ocorrencia_grave(n, idx, qn):
    """Do cálculo (treliça) ao 3D, pilar central e N = qn por estaca. Pegavam antes: a faixa larga (1,2·φ, duas
    camadas) da estaca de canto dentro da dobra do U de baixo da gaiola y; as pernas do ∩ (passo regular) junto das
    do U de outra posição, em planos a um ø."""
    b, arm = _dimensionado(n, idx, qn)
    assert _sem_grave(b, arm) == []


# ------------------------------------------------------------------ relação de ferros
def test_c_pelas_medidas_externas_com_pino_grande_nao_e_aviso():
    """U ø25 124/518/124: C = 766 (soma das externas, convenção do escritório); o eixo com o pino 8ø (Tabela 9.1) dá
    ~756. O aviso de C desatualizado não acusa a peça certa."""
    from estructo.desenho import relacao_ferros as rf
    b, arm = _dimensionado(16, 0, 600.0)
    from estructo.aplicacoes.blocos_do_modelo import _armar
    _a, desenhar = _armar(b, 4, arm)
    doc = desenhar(b, arm)
    assert any(o.ferro.bitola >= 20 and o.ferro.comprimento_cm for o in doc.objetos if o.ferro is not None)
    assert [a for a in rf.conferir(doc) if a.codigo == "COMPRIMENTO-DECLARADO"] == []


@pytest.mark.parametrize("n, qn", [(4, 600.0), (9, 600.0), (16, 600.0), (16, 1000.0), (9, 2000.0)])
def test_tirantes_e_gaiolas_iguais_nas_duas_direcoes(n, qn):
    """Eng. Rodrigo (22/11/2026): «mantenha o comprimento dos tirantes iguais nas duas direções». No bloco quadrado
    as peças x e y de cada família (faixa, malha, gaiola) saem com os mesmos trechos e o mesmo C."""
    _b, arm = _dimensionado(n, 0, qn)
    por = {}
    for p in arm.pecas:
        fam = p.familia.split()
        if len(fam) == 2 and fam[1] in ("x", "y"):
            por.setdefault((fam[0], p.camada, fam[1]), set()).add((p.bitola, tuple(p.trechos), p.comprimento_cm))
    for (fam, cam, d), v in por.items():
        if d == "x":
            assert v == por[(fam, cam, "y")], (fam, cam)
