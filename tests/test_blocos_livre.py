"""Q.9j: bloco livre (estacas em posição qualquer, D-483), do lançamento ao detalhe.

Oráculos independentes (cálculo manual no próprio teste):
- contorno: retas paralelas aos lados do polígono das estacas a c = D/2 + folga, cantos agudos cortados pela
  perpendicular à bissetriz a c do eixo; as interseções são feitas à mão (Cramer) com as equações das retas escritas
  aqui, não pelo recorte de semiplanos do código;
- reações: bloco de 3 estacas (isostático), só equilíbrio de forças verticais e de momentos (ΣR = N, ΣR·x = 0,
  ΣR·y = 0), independente do método de reações;
- o triângulo equilátero do catálogo (contorno do teste dos poligonais, lados 46,19 e 171,18) sai igual pelo livre.
"""
from __future__ import annotations

import math

import pytest

from estructo.fundacoes.blocos import armacao as ar
from estructo.fundacoes.blocos import arranjos as an
from estructo.fundacoes.blocos import reacoes as rc
from estructo.fundacoes.blocos.contrato import Bloco, Carregamento, Esforcos, Estaca, PilarNoBloco, retangulo
from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import blocos as bl
from estructo.modelo import elementos as el

# D-2238: oráculos com a carga da viga inteira no trecho deformável (padrão anterior)
pytestmark = pytest.mark.usefixtures("carga_viga_no_rigido_antes_d2238")

D, FOLGA = 0.40, 0.15
C = D / 2 + FOLGA                     # 0,35 m


def _lados(poli):
    return [math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(poli, poli[1:] + poli[:1])]


def _cramer(r1, r2):
    """Interseção de a1·x + b1·y = d1 e a2·x + b2·y = d2."""
    (a1, b1, d1), (a2, b2, d2) = r1, r2
    det = a1 * b2 - a2 * b1
    return ((d1 * b2 - d2 * b1) / det, (a1 * d2 - a2 * d1) / det)


def _mesmo_poligono(a, b, tol=1e-6):
    assert len(a) == len(b)
    for p in b:
        assert min(math.dist(p, q) for q in a) < tol, (p, a)


# ------------------------------------------------------------------ contorno
def test_contorno_triangulo_retangulo_manual():
    """Estacas em (0; 0), (2; 0) e (0; 1), c = 0,35.
    Retas dos lados (normal para fora): y = −c; x = −c; hipotenusa (x + 2y)/√5 = 2/√5 + c.
    Ângulos internos: 90° em (0; 0) (não corta), arctg(1/2) = 26,57° em (2; 0) e 63,43° em (0; 1) (cortam).
    Corte em (2; 0): bissetriz para fora u1 = −(a + b)/|a + b| com a = (−1; 0) e b = (−2; 1)/√5;
    reta u1·p = u1·(2; 0) + c. Corte em (0; 1): a = (0; −1), b = (2; −1)/√5, reta u2·p = u2·(0; 1) + c.
    Vértices (anti-horário): y=−c ∩ x=−c; y=−c ∩ corte1; corte1 ∩ hipotenusa; hipotenusa ∩ corte2; corte2 ∩ x=−c."""
    s5 = math.sqrt(5)
    base = (0.0, 1.0, -C)
    esq = (1.0, 0.0, -C)
    hip = (1 / s5, 2 / s5, 2 / s5 + C)

    def corte(v, a, b):
        sx, sy = -(a[0] + b[0]), -(a[1] + b[1])
        m = math.hypot(sx, sy)
        return (sx / m, sy / m, sx / m * v[0] + sy / m * v[1] + C)
    c1 = corte((2, 0), (-1, 0), (-2 / s5, 1 / s5))
    c2 = corte((0, 1), (0, -1), (2 / s5, -1 / s5))
    esperado = [_cramer(base, esq), _cramer(base, c1), _cramer(c1, hip), _cramer(hip, c2), _cramer(c2, esq)]
    # números de conferência: canto reto (−0,35; −0,35); o corte em (2; 0) a 0,35 do eixo
    assert esperado[0] == pytest.approx((-0.35, -0.35))
    meio = ((esperado[1][0] + esperado[2][0]) / 2, (esperado[1][1] + esperado[2][1]) / 2)
    assert math.dist(meio, (2, 0)) == pytest.approx(C)
    obtido = an.contorno_livre([(0, 0), (2, 0), (0, 1)], D, FOLGA)
    _mesmo_poligono(obtido, esperado)


def test_contorno_grade_retangular_igual_ao_catalogo():
    """Grade 2 × 3 (ângulos de 90°, nenhum corte): o mesmo retângulo do catálogo, a c dos eixos."""
    pts = an.CATALOGO[6][0].coordenadas(D, 3.0)
    _mesmo_poligono(an.contorno_livre(pts, D, FOLGA), an.contorno(pts, D, FOLGA))
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    assert len(an.contorno_livre(pts, D, FOLGA)) == 4
    assert max(x for x, _y in an.contorno_livre(pts, D, FOLGA)) == pytest.approx(max(xs) + C)
    assert min(y for _x, y in an.contorno_livre(pts, D, FOLGA)) == pytest.approx(min(ys) - C)


def test_contorno_triangulo_equilatero_igual_ao_catalogo():
    """ø50 a 125 cm, folga 15 (o B2=B3=B22): lados 46,19 (chanfros) e 171,18 (conta à mão em test_blocos_poligonais)."""
    pts = an.CATALOGO[3][0].coordenadas(0.50, 2.5)
    lados = sorted(v * 100 for v in _lados(an.contorno_livre(pts, 0.50, 0.15)))
    assert lados[:3] == pytest.approx([46.19] * 3, abs=0.01)
    assert lados[3:] == pytest.approx([171.18] * 3, abs=0.01)


def test_contorno_pentagono_sem_corte():
    """Pentágono regular (ângulo interno 108° > 90°): 5 lados paralelos aos das estacas, cada um a c do lado."""
    pts = an.CATALOGO[5][2].coordenadas(D, 3.0)
    ctn = an.contorno_livre(pts, D, FOLGA)
    assert len(ctn) == 5
    env = an._envoltoria(pts)
    for (ax, ay), (bx, by) in zip(env, env[1:] + env[:1]):
        comp = math.hypot(bx - ax, by - ay)
        nx, ny = (by - ay) / comp, -(bx - ax) / comp
        assert max(nx * x + ny * y for x, y in ctn) - (nx * ax + ny * ay) == pytest.approx(C)


def test_contorno_retangular_e_alinhadas():
    """Retangular: retângulo dos eixos a c. Alinhadas a 45°: retângulo girado, 2·c de largura e d + 2·c de comprimento."""
    pts = [(0.0, 0.0), (1.3, 0.2), (0.4, 1.0)]
    _mesmo_poligono(an.contorno_livre(pts, D, FOLGA, an.CONTORNO_RETANGULAR),
                    [(-C, -C), (1.3 + C, -C), (1.3 + C, 1.0 + C), (-C, 1.0 + C)])
    lin = [(0.0, 0.0), (0.8, 0.8), (1.6, 1.6)]
    lados = sorted(_lados(an.contorno_livre(lin, D, FOLGA)))
    assert lados == pytest.approx([2 * C, 2 * C, 1.6 * math.sqrt(2) + 2 * C, 1.6 * math.sqrt(2) + 2 * C])


def test_problemas_livre():
    assert an.problemas_livre([(0, 0), (1.2, 0), (0, 1.2)], D) == []
    assert "pelo menos 3" in an.problemas_livre([(0, 0), (1.2, 0)], D)[0]
    erros = an.problemas_livre([(0, 0), (0.3, 0), (0, 1.2)], D)
    assert erros and "E1 e E2 se cortam" in erros[0]


def test_arranjo_livre_sem_centrar():
    arr = an.livre([(0.5, 0.0), (-0.5, 0.0), (0.5, 1.0)])
    assert arr.n == 3 and arr.tipo == an.LIVRE and arr.nome == an.NOME_LIVRE
    assert arr.coordenadas(0.4, 3.0) == [(0.5, 0.0), (-0.5, 0.0), (0.5, 1.0)]


# ------------------------------------------------------------------ reações (equilíbrio, bloco isostático)
def test_reacoes_tres_estacas_por_equilibrio():
    """Estacas E1 (−0,75; −0,5), E2 (0,75; −0,5), E3 (0,75; 1,0); pilar na origem com N = 1000 kN, sem peso próprio.
    ΣR = 1000; ΣR·x = 0: −0,75·R1 + 0,75·R2 + 0,75·R3 = 0 → R1 = R2 + R3 = 500;
    ΣR·y = 0: −0,5·500 − 0,5·R2 + 1,0·R3 = 0 e R2 + R3 = 500 → R2 = 166,67, R3 = 333,33."""
    pts = [(-0.75, -0.5), (0.75, -0.5), (0.75, 1.0)]
    b = Bloco("BL", tuple(an.contorno_livre(pts, D, FOLGA)), 0.9,
              tuple(Estaca(f"E{i}", x, y, D) for i, (x, y) in enumerate(pts, 1)),
              (PilarNoBloco("P1", 0.0, 0.0, retangulo(0.3, 0.3)),), embutimento=0.05)
    carga = Carregamento("N", {"P1": Esforcos(N=1000.0)}, com_peso_proprio=False)
    r = {x.id: x.normal for x in rc.rigido_6gl(b, carga).estacas}
    assert [r["E1"], r["E2"], r["E3"]] == pytest.approx([500.0, 500 / 3, 1000 / 3], rel=1e-6)


# ------------------------------------------------------------------ modelo (lançamento e edição)
def _caso():
    ed = Edificio("Livre", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                      Pavimento("Tipo", 3.0, 3.0, "Tipo")])
    fund, tipo = ed.pavimentos
    p = el.Pilar("P1", id="P1", x=4.0, y=3.0, nasce_pavimento_id=fund.id, morre_pavimento_id=tipo.id,
                 nasce_em="Pilar, sapata, bloco, tubulão ou cortina")
    el.sincronizar_lances(ed, p)
    for lc in p.lances:
        lc.b, lc.h = 0.30, 0.50
    ed.pilares.append(p)
    return Projeto(edificios=[ed]), ed, fund


PTS = [(-0.9, 0.6), (0.3, 0.75), (1.0, -0.1), (0.2, -0.8), (-0.8, -0.5), (0.0, 0.0)]


def test_lancar_e_editar_bloco_livre():
    _proj, ed, fund = _caso()
    b = bl.bloco_sob_pilares(ed, fund.id, ["P1"], an.livre(PTS), D, nome="B7", altura=0.90)
    assert b.arranjo == an.NOME_LIVRE and b.forma_contorno == an.CONTORNO_POLIGONAL
    assert [c for e in b.estacas for c in (e.x, e.y)] == pytest.approx([c for q in PTS for c in q])   # sem centrar
    _mesmo_poligono(b.contorno, an.contorno_livre(PTS, D, FOLGA))
    v = bl.parametros_do_bloco(b)
    assert v["arranjo"] == an.NOME_LIVRE
    assert [c for q in v["estacas"] for c in q] == pytest.approx([c for q in PTS for c in q])
    assert v["contorno"] == an.CONTORNO_POLIGONAL and v["altura"] == pytest.approx(0.90)
    with pytest.raises(ValueError, match="se cortam"):
        bl.bloco_sob_pilares(ed, fund.id, ["P1"], an.livre([(0, 0), (0.2, 0), (0, 1.2)]), D)


def test_bloco_com_estaca_inserida_edita_como_livre():
    """Antes do Q.9j a edição inferia o arranjo do catálogo e o «Aplicar» perdia a estaca inserida."""
    _proj, ed, fund = _caso()
    b = bl.bloco_sob_pilares(ed, fund.id, ["P1"], an.CATALOGO[4][0], D, altura=0.90)
    b.estacas.append(Estaca("E5", 0.30, 0.0, D))
    b.arranjo = ""
    v = bl.parametros_do_bloco(b)
    assert v["arranjo"] == an.NOME_LIVRE and len(v["estacas"]) == 5
    assert v["contorno"] == an.CONTORNO_RETANGULAR


# ------------------------------------------------------------------ detalhe (fluxo dos poligonais, D-481)
def _contrato(pts=PTS, forma=an.CONTORNO_POLIGONAL):
    return Bloco("B7", tuple(an.contorno_livre(pts, D, FOLGA, forma)), 0.90,
                 tuple(Estaca(f"E{i}", x, y, D) for i, (x, y) in enumerate(pts, 1)),
                 (PilarNoBloco("P1", 0.0, 0.0, retangulo(0.30, 0.50)),), embutimento=0.05, fck=30.0, cobrimento=0.04)


def test_detalhe_de_partida_feixes_nos_lados_do_poligono():
    """Sem esforço (armação de partida): um feixe por lado do polígono das estacas (5 lados; a estaca do meio, sob o
    pilar, fica dentro), cinta em duas barras, malhas x e y (o arranjo dos poligonais, D-481)."""
    b = _contrato()
    arm = ar.armar_bloco(b, ar.Necessidades())
    fam = [p.familia for p in arm.pecas]
    assert fam.count("tirante lado") == 5 and fam.count("cinta") == 2
    assert "malha x" in fam and "malha y" in fam
    env = {tuple(sorted(((round(b.estacas[i].x, 6), round(b.estacas[i].y, 6)),
                         (round(b.estacas[j].x, 6), round(b.estacas[j].y, 6)))))
           for i, j in __import__("estructo.fundacoes.blocos.poligonal", fromlist=["x"]).envoltoria_estacas(b)}
    linhas = {tuple(sorted(((round(p.linha[0], 6), round(p.linha[1], 6)), (round(p.linha[2], 6), round(p.linha[3], 6)))))
              for p in arm.pecas if p.familia == "tirante lado"}
    assert linhas == env
    for p in arm.pecas:                       # mínimo de 3 barras por feixe (D-480)
        if p.familia == "tirante lado":
            assert p.quantidade >= 3


def test_detalhe_documento_do_bloco_livre():
    from estructo.aplicacoes.blocos_do_modelo import _armar
    from estructo.aplicacoes import bloco_poligonal_desenho as bp
    b = _contrato()
    arm, desenhar = _armar(b)
    assert desenhar is bp.documento
    doc = desenhar(b, arm)
    textos = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]
    assert "PLANTA" in textos and any("CORTE" in t for t in textos)


def test_detalhe_contorno_retangular_fora_de_grade():
    """Contorno retangular com as estacas fora de grade: malha uniforme do B1/B13 (D-437) ou, com 3 estacas, o arranjo
    dos poligonais; nunca a recusa por tirante oblíquo."""
    for pts in ([(-0.6, 0.6), (0.6, 0.5), (0.6, -0.6), (-0.5, -0.6)], [(-0.6, 0.4), (0.6, 0.6), (0.0, -0.6)],
                PTS):
        arm = ar.armar_bloco(_contrato(pts, an.CONTORNO_RETANGULAR), ar.Necessidades())
        assert arm.pecas


# ------------------------------------------------------------------ janela de lançamento
def test_janela_bloco_livre(qtbot):
    """«Livre» no número de estacas: a tabela começa com o arranjo do catálogo que estava na janela (4 estacas a
    3·D = 1,20: (±0,60; ±0,60)), a prévia segue a tabela, estaca sobre outra bloqueia o Aplicar e os valores levam
    as posições e o contorno."""
    from estructo_ui.blocos.lancamento import DialogoBloco, montar_bloco
    d = DialogoBloco(anteriores={"n": 4, "diametro": 0.40, "espacamento": 3.0, "folga": 0.15})
    qtbot.addWidget(d)
    d.n.setCurrentIndex(d.n.findData(an.NOME_LIVRE))
    assert d.e_livre() and not d.arranjo.isVisibleTo(d) and d.tabela.isVisibleTo(d)
    pts = d.estacas_livres()
    assert [c for q in sorted(pts) for c in q] == pytest.approx([-0.6, -0.6, -0.6, 0.6, 0.6, -0.6, 0.6, 0.6])
    assert d.previa.medidas() == pytest.approx((1.90, 1.90))
    d.botao_mais.click()                              # 5ª estaca a 1,20 à direita da última
    assert len(d.estacas_livres()) == 5 and d.botao_aplicar.isEnabled()
    d.tabela.item(4, 0).setText("0,1")
    d.tabela.item(4, 1).setText("0")
    assert d.botao_aplicar.isEnabled()                # a 0,85 das outras: só aviso no cálculo
    d.tabela.item(4, 0).setText("0,5")
    d.tabela.item(4, 1).setText("0,5")                # a 0,14 da (0,6; 0,6): se cortam
    assert not d.botao_aplicar.isEnabled() and "se cortam" in d.erro_livre.text()
    d.tabela.item(4, 0).setText("0")
    d.tabela.item(4, 1).setText("0")
    d.contorno.setCurrentIndex(d.contorno.findData(an.CONTORNO_RETANGULAR))
    v = d.valores()
    assert v["arranjo"] == an.NOME_LIVRE and v["contorno"] == an.CONTORNO_RETANGULAR and len(v["estacas"]) == 5
    d.previa.grab()
    _proj, ed, fund = _caso()
    b = montar_bloco(v, ed, fund.id, ["P1"], "B1")
    assert len(b.estacas) == 5 and b.forma_contorno == an.CONTORNO_RETANGULAR
    # a edição reabre com a tabela
    d2 = DialogoBloco(anteriores=bl.parametros_do_bloco(b), editar="B1", pilares=("P1",))
    qtbot.addWidget(d2)
    assert d2.e_livre() and len(d2.estacas_livres()) == 5
    assert d2.contorno.currentData() == an.CONTORNO_RETANGULAR


# ------------------------------------------------------------------ fatia completa (pórtico → emissão)
def test_fatia_bloco_livre_do_portico_a_emissao(tmp_path):
    """O caso da fatia de blocos (`test_fatia_bloco`: P1 50 × 20, Nk = 165 kN) com o bloco livre de 4 estacas ø40
    fora de grade sob o P1. Oráculo de equilíbrio (à mão): ΣR(CAR1) = Nk + peso próprio do bloco = 165 + 25·A·h, A a
    área do contorno (fórmula do polígono). Fluxo: dimensiona sem erro, sai o detalhe dimensionado (sem «partida»),
    verifica e emite o DXF com o nome do bloco."""
    import sys
    from dataclasses import replace

    import ezdxf

    sys.path.insert(0, __import__("os").path.dirname(__file__))
    from test_fatia_pilar_2 import caso

    from estructo.aplicacoes import detalhar as dt
    from estructo.desenho import arvore_detalhes as ad
    from estructo.desenho import emitir as emt
    from estructo.desenho import verificacao as vf
    from estructo.fundacoes.blocos import processamento as pb
    from estructo.modelo import comandos as cmd
    from estructo.modelo import emissao as em
    proj, ed = caso()
    fund = ed.pavimentos[0]
    fund.sapatas.clear()
    p1 = ed.pilares[0]
    pts = [(-0.6, 0.6), (0.6, 0.5), (0.6, -0.6), (-0.5, -0.6)]
    b = bl.bloco_sob_pilares(ed, fund.id, [p1.id], an.livre(pts), 0.40, nome="B1", altura=0.80, embutimento=0.05)
    b.estacas = [replace(e, adm_compressao=400.0) for e in b.estacas]
    fund.blocos.append(b)
    proc = pb.processar(proj, ed)
    item = proc.ordenados()[0]
    assert item.erro is None and item.armacao is not None, item.erro
    area = abs(sum(a[0] * c[1] - c[0] * a[1] for a, c in zip(b.contorno, b.contorno[1:] + b.contorno[:1]))) / 2
    nk = 2 * 30.0 * 5.0 / 2 + 25.0 * 0.50 * 0.20 * 3.0 * 2
    reac = item.resultado.envoltoria.por_combinacao["CAR1"]
    soma = sum(reac.reacao(e.id).normal for e in b.estacas)
    assert soma == pytest.approx(nk + 25.0 * area * 0.80, rel=1e-6)
    hist = cmd.Historico(proj)
    res = dt.detalhar(proj, ed, ("blocos",), blocos=proc)
    assert not [a for a in res.avisos if "partida" in a], res.avisos
    hist.executar(res.diferenca)
    docs = [d for d in ed.documentos if d.tipo == "armadura_fundacao" and d.nome.startswith("B1")]
    assert docs
    for d in docs:
        hist.executar(vf.verificar(ed, d.id))
    folha = em.Folha("Det. arm. blocos", "Armação de blocos", "A1", "")
    ed.folhas.append(folha)
    r = ad.puxar_com_continuacao(ed, folha.id, [d.id for d in docs], max_folhas=2)
    assert not r.nao_couberam
    hist.executar(r.diferenca)
    em.salvar_folha(folha)
    saida = emt.emitir(proj, ed, [folha.id], tmp_path, "27/11/2026")
    assert saida.folhas[0].status == em.EMITIDA
    dxf = next(p for p in saida.arquivos if p.lower().endswith(".dxf"))
    textos = [e.dxf.text for blk in ezdxf.readfile(dxf).blocks for e in blk.query("TEXT")]
    assert any("B1" in t for t in textos)
