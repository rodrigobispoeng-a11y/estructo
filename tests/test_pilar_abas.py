"""K.2e3 (decisão do Eng. Rodrigo, 11/11/2026 22h25, "Abas independentes"): pilar Em L e Em U pelas abas, cada uma com
comprimento e espessura; no Em L, o canto em que as abas se encontram (D-83).

Oráculos à mão (eixos locais do pilar, ângulo 0, caixa envolvente centrada no ponto de inserção "Centro"):
- L de abas 0,60 × 0,20 e 0,60 × 0,20, encontro no Canto 1: caixa 0,60 × 0,60 de (−0,3; −0,3) a (0,3; 0,3);
  A = 0,60·0,20 + 0,20·0,40 = 0,20; centroide a 0,22 do canto nas duas direções → (−0,08; −0,08);
  Iy = Iz = [0,6·0,2³/12 + 0,12·0,12²] + [0,2·0,4³/12 + 0,08·0,18²] = 0,002128 + 0,0036587 = 0,0057867 m⁴.
- Encontro no Canto 3 (o oposto): espelhado nas duas direções → centroide (0,08; 0,08).
- L de abas diferentes 0,80 × 0,20 (ao longo do x) e 0,40 × 0,15 (ao longo do y), Canto 1: caixa 0,80 × 0,40;
  A = 0,16 + 0,15·0,20 = 0,19; centroide no canto da caixa: x = (0,16·0,40 + 0,03·0,075)/0,19 = 0,348684,
  y = (0,16·0,10 + 0,03·0,30)/0,19 = 0,131579.
- U de alma 0,80 × 0,20, aba esquerda 0,50 × 0,20 e direita 0,40 × 0,15: caixa 0,80 × 0,50;
  A = 0,16 + 0,20·0,30 + 0,15·0,20 = 0,25."""
from __future__ import annotations

import pytest

from estructo.geometria import poligonos as pg
from estructo.geometria.solidos import contorno_do_pilar
from estructo.modelo import Pavimento
from estructo.modelo import elementos as el
from tests.test_portico_espacial import _pilar, _projeto


def _ed(forma, abas, canto="Canto 1"):
    proj, ed = _projeto([Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    fund = ed.pavimentos[0]
    p = _pilar(ed, "P1", 0.0, 0.0, 0.2, 0.2, fund, fund, forma=forma, canto_abas=canto)
    for lc in p.lances:
        el.definir_abas(p, lc, abas)
    return proj, ed, p


def _cent(p):
    return pg.centroide(list(contorno_do_pilar(p, p.lances[0])))


def _area(p):
    return abs(pg.area_assinada(list(contorno_do_pilar(p, p.lances[0]))))


def test_l_simetrico_no_canto_1_e_no_canto_3():
    _proj, _ed_, p = _ed("Em L", [(0.6, 0.2), (0.6, 0.2)])
    assert _area(p) == pytest.approx(0.20, rel=1e-12)
    assert _cent(p) == pytest.approx((-0.08, -0.08), abs=1e-12)
    assert (p.lances[0].b, p.lances[0].h) == pytest.approx((0.6, 0.6))          # caixa envolvente
    p.canto_abas = "Canto 3"
    assert _cent(p) == pytest.approx((0.08, 0.08), abs=1e-12)


def test_l_de_abas_diferentes():
    _proj, _ed_, p = _ed("Em L", [(0.8, 0.2), (0.4, 0.15)])
    assert _area(p) == pytest.approx(0.19, rel=1e-12)
    assert _cent(p) == pytest.approx((-0.4 + 0.348684, -0.2 + 0.131579), abs=1e-6)


def test_u_de_abas_diferentes():
    _proj, _ed_, p = _ed("Em U", [(0.8, 0.2), (0.5, 0.2), (0.4, 0.15)])
    assert _area(p) == pytest.approx(0.25, rel=1e-12)
    assert (p.lances[0].b, p.lances[0].h) == pytest.approx((0.8, 0.5))


def test_portico_gera_a_secao_do_l():
    from estructo.analitico import portico
    proj, ed, p = _ed("Em L", [(0.6, 0.2), (0.6, 0.2)])
    s = portico.gerar(proj, ed)
    assert not any(d.codigo == "K2-SECAO" for d in s.erros)
    (b,) = s.barras_de(p.id)
    sec = next(x for x in s.secoes if x.id == b.secao_id)
    assert sec.area == pytest.approx(0.20, rel=1e-12)
    assert (sec.iy, sec.iz) == pytest.approx((0.0057867, 0.0057867), rel=1e-4)
    assert (s.no(b.no_i).x, s.no(b.no_i).y) == pytest.approx((-0.08, -0.08), abs=1e-12)


def test_validacao_espessura_maior_que_a_aba():
    _proj, ed, p = _ed("Em L", [(0.6, 0.2), (0.6, 0.2)])
    p.lances[0].abas = [(0.6, 0.7), (0.6, 0.2)]                              # espessura 0,70 > aba de 0,60
    erros = [x for x in el.validar_pilar(ed, p, "p") if "abas" in x.caminho]
    assert erros and "espessura" in erros[0].mensagem


def test_titulo_l_e_u():
    from estructo import planta as pl
    for forma, abas, texto in (("Em L", [(0.6, 0.2), (0.4, 0.2)], "L60/40"),
                               ("Em U", [(0.8, 0.2), (0.5, 0.2), (0.4, 0.15)], "U80/50")):
        _proj, ed, p = _ed(forma, abas)
        fig = next(f for f in pl._figuras_pilares(ed, ed.pavimentos[0]) if f.elemento_id == p.id)
        assert fig.dimensao == texto


def test_painel_escolhe_l_e_muda_uma_aba():
    from estructo_ui.janelas.elementos import AtributosPilar
    _proj, ed, p = _ed("Retangular", None)
    for lc in p.lances:
        lc.b, lc.h = 0.6, 0.5
    a = AtributosPilar(ed, p, ed.pavimentos[0].id)
    a["forma"] = "Em L"
    assert p.lances[0].abas is not None and (p.lances[0].b, p.lances[0].h) == pytest.approx((0.6, 0.5))
    a["aba2_e"] = 0.25
    assert p.lances[0].abas[1] == pytest.approx((0.5, 0.25))
    assert a["aba2_e"] == pytest.approx(0.25) and a["aba3_c"] is None          # o L não tem a terceira aba
    a["forma"] = "Retangular"
    assert p.lances[0].abas is None


def test_perfil_continua_recusado():
    from estructo.analitico import portico
    proj, ed, p = _ed("Perfil", None)
    assert "K2-SECAO" in {d.codigo for d in portico.gerar(proj, ed).erros}


def test_abas_gravam_e_voltam(tmp_path):
    from estructo.modelo.arquivo import abrir, salvar
    proj, ed, p = _ed("Em U", [(0.8, 0.2), (0.5, 0.2), (0.4, 0.15)])
    from estructo.modelo import Obra
    proj.obra = Obra("X", autores=["A"])
    lido = abrir(salvar(proj, tmp_path / "u.estr"))
    q = lido.edificios[0].pilares[0]
    assert q.forma == "Em U" and q.lances[0].abas == [(0.8, 0.2), (0.5, 0.2), (0.4, 0.15)]


# --- revisão K.2e3 (rodada 1) ----------------------------------------------------------------------------------------

def _normalizado(pts):
    return [c for q in sorted((round(x, 7) + 0.0, round(y, 7) + 0.0) for x, y in pts) for c in q]


def test_l_canto_2_e_canto_4():
    """Canto 2 espelha o Canto 1 em x → centroide (0,08; −0,08); Canto 4 espelha em y → (−0,08; 0,08)."""
    _proj, _ed_, p = _ed("Em L", [(0.6, 0.2), (0.6, 0.2)], "Canto 2")
    assert _cent(p) == pytest.approx((0.08, -0.08), abs=1e-12)
    p.canto_abas = "Canto 4"
    assert _cent(p) == pytest.approx((-0.08, 0.08), abs=1e-12)


def test_u_centroide():
    """U do oráculo do topo: alma 0,16 em (0,40; 0,10); aba esquerda 0,20 × 0,30 = 0,06 em (0,10; 0,35); aba direita
    0,15 × 0,20 = 0,03 em (0,725; 0,30). x = (0,064 + 0,006 + 0,02175)/0,25 = 0,367; y = (0,016 + 0,021 + 0,009)/0,25
    = 0,184, no canto da caixa 0,80 × 0,50; com a caixa centrada: (−0,033; −0,066)."""
    _proj, _ed_, p = _ed("Em U", [(0.8, 0.2), (0.5, 0.2), (0.4, 0.15)])
    assert _cent(p) == pytest.approx((-0.033, -0.066), abs=1e-12)


def test_planta_nova_herda_as_abas():
    """Revisor (1): ao estender o morre, o lance novo copia as abas do vizinho e o pórtico continua aceitando."""
    from estructo.analitico import portico
    proj, ed = _projeto([Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Tipo", 3.0, 3.0, "Tipo"),
                         Pavimento("Cobertura", 6.0, 3.0, "Cobertura")])
    fund, tipo, cob = ed.pavimentos
    p = _pilar(ed, "P1", 0.0, 0.0, 0.2, 0.2, fund, fund, forma="Em L")      # D-590: chega ao Tipo
    el.definir_abas(p, p.lances[0], [(0.6, 0.2), (0.6, 0.2)])
    p.morre_pavimento_id = cob.id
    el.sincronizar_lances(ed, p)
    assert [lc.abas for lc in p.lances] == [[(0.6, 0.2), (0.6, 0.2)]] * 2
    assert p.lances[1].abas is not p.lances[0].abas
    assert not any(d.codigo == "K2-SECAO" for d in portico.gerar(proj, ed).erros)


@pytest.mark.parametrize("forma, abas, canto, insercao", [
    ("Em L", [(0.6, 0.2), (0.4, 0.15)], "Canto 2", "Canto 1"),
    ("Em L", [(0.8, 0.2), (0.4, 0.15)], "Canto 3", "Centro"),
    ("Em U", [(0.8, 0.2), (0.5, 0.2), (0.4, 0.15)], "Canto 1", "Canto 1"),
    ("Em U", [(0.8, 0.2), (0.5, 0.2), (0.4, 0.15)], "Canto 1", "Canto 3"),
])
@pytest.mark.parametrize("eixo", [((0.0, 0.0), (1.0, 0.0)), ((2.0, 0.0), (2.0, 1.0)), ((0.0, 0.0), (1.0, 2.0))])
def test_espelhar_l_e_u(forma, abas, canto, insercao, eixo):
    """Revisor (2). Oráculo: o contorno do pilar espelhado é a reflexão, ponto a ponto, do contorno original pela reta
    (fórmula da reflexão por uma reta, independente do comando)."""
    import math
    from estructo.modelo import comandos as cm
    _proj, ed, p = _ed(forma, abas, canto)
    p.x, p.y, p.angulo, p.insercao = 0.7, 0.3, 0.4, insercao
    (ax, ay), (bx, by) = eixo
    th = math.atan2(by - ay, bx - ax)
    c2, s2 = math.cos(2 * th), math.sin(2 * th)

    def refletir(q):
        u, v = q[0] - ax, q[1] - ay
        return (ax + c2 * u + s2 * v, ay + s2 * u - c2 * v)
    esperado = _normalizado(refletir(q) for q in contorno_do_pilar(p, p.lances[0]))
    cm.aplicar(ed, cm.espelhar(ed, [p.id], eixo[0], eixo[1], apagar_originais=True))
    novo = next(x for x in ed.pilares if x.id == p.id)
    assert _normalizado(contorno_do_pilar(novo, novo.lances[0])) == pytest.approx(esperado, abs=1e-9)


def test_pincel_leva_as_abas():
    """Revisor (3): pincel de um L para um retangular leva a forma e as abas."""
    from estructo.modelo import comandos as cm
    _proj, ed, p = _ed("Em L", [(0.6, 0.2), (0.6, 0.2)])
    fund = ed.pavimentos[0]
    alvo = _pilar(ed, "P2", 3.0, 0.0, 0.2, 0.4, fund, fund)
    cm.aplicar(ed, cm.aplicar_propriedades(ed, p.id, [alvo.id]))
    alvo = next(x for x in ed.pilares if x.id == alvo.id)
    assert alvo.forma == "Em L" and alvo.lances[0].abas == [(0.6, 0.2), (0.6, 0.2)]


def test_assinatura_percebe_a_espessura_da_aba():
    """Revisor (4): mudar a espessura de uma aba sem mudar a caixa muda a seção do elemento físico."""
    _proj, ed, p = _ed("Em L", [(0.6, 0.2), (0.6, 0.2)])
    antes = next(e for e in el.elementos_fisicos(ed) if e.id == p.id).secao
    el.definir_abas(p, p.lances[0], [(0.6, 0.2), (0.6, 0.25)])
    assert (p.lances[0].b, p.lances[0].h) == pytest.approx((0.6, 0.6))
    assert next(e for e in el.elementos_fisicos(ed) if e.id == p.id).secao != antes
