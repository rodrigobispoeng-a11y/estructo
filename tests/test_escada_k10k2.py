"""K.10k2 (D-2722): os U que ligam o degrau à viga na espinha de peixe sem espelho.

Oráculo à mão (caso padrão da plissada: b 115, p 30, e 17,5, placa 8, c 2,5, viga 20 × 40, C25, 8 degraus, sem carga
lançada: 1,0 + 3,0 kN/m²): tg α = 0,583333, 1/cos α = 1,157704, cos α = 0,863779, sen α = 0,503871.
- tombamento: metade da largura, 3·0,30·0,575·0,2875 = 0,1488 < 2,5·0,575 = 1,4375 kN·m → Md = 1,4·1,4375 = 2,0125;
  z = 0,9·(0,20 − 0,025 − 0,00315) = 0,154665 m; As = 2,0125/0,154665/43,478 = 0,29928 cm² no ramo tracionado;
- deslizamento: peso = 25·(0,08·1,15·0,30 + 0,20·0,175·0,30/2) + 1,0·1,15·0,30 = 0,82125 + 0,345 = 1,16625 kN; força
  2,5 > 3·1,15·0,30 = 1,035; Vd = 1,4·3,66625·0,503871 = 2,58624 kN; As = 2,58624/(0,6·43,478) = 0,09914 cm²;
- mínimo: fctm = 0,3·25^(2/3) = 2,5650 MPa; 0,2·2,5650/500·20·100 = 2,0520 cm²/m > 1,5; × 0,30·1,157704 = 0,71267 cm²;
- por ramo: máx(0,29928 + 0,04957; 0,35634) = 0,35634 → 2 U ø6,3 (2·0,311725 = 0,62345);
- 1º U do degrau: a negativa do degrau está em s = 0,029; mais 2 cm livres e (8 + 6,3)/2 mm: s = 0,05615; do ramo de cima
  (z = 0,175 − 0,02815 = 0,14685) ao topo da viga (−0,08 + 0,583333·s) na perpendicular: (0,14685 + 0,08 −
  0,032754)·0,863779 = 0,16766 m; mais ℓb (ø6,3, C25) = 24 cm: 40,77 → perna de 41 cm; C = 41 + 15 + 41 = 97;
- dentro da viga: 41 − 16,77 = 24,23 cm ≥ ℓb,nec = máx(24·0,34885/0,62345 = 13,43; 7,2; 6,3; 10) = 13,43 cm.
"""
from __future__ import annotations

import dataclasses

import pytest
import test_escada_plissada_d542 as tp

from estructo import memoria as me
from estructo.aplicacoes import escada_aplicacao as ea
from estructo.aplicacoes import escada_lisa as el
from estructo.aplicacoes import escada_viga as ev
from estructo.aplicacoes import memorias
from estructo.colisao import colocacao as cl
from estructo.colisao import ocorrencias as oc


def _caso(cs=None, **extra):
    esc, ap, par, c = tp._caso(cs or {"ai": 0, "as": 0})
    dados = {"tipo": "Espinha de peixe", "espessura": 0.08} | extra
    return dataclasses.replace(esc, **dados), ap, par, c


def test_ligacao_a_mao():
    esc, ap, par, c = _caso()
    arm = el.armar(esc, c, par, ap, 25.0)
    g, p = arm.geo["ligacao"], arm.peca("degrau ligação")
    r = g["calculo"]
    assert (r.md, r.vd, r.z) == (pytest.approx(2.0125), pytest.approx(2.58624, abs=1e-5), pytest.approx(0.154665))
    assert (r.as_m, r.as_v, r.as_min) == (pytest.approx(0.29928, abs=1e-5), pytest.approx(0.09914, abs=1e-5),
                                          pytest.approx(0.71267, abs=1e-5))
    assert r.as_ramo == pytest.approx(0.35634, abs=1e-5) and g["atende"]
    assert (p.grupos, p.quantidade, p.bitola, p.comprimento_cm) == (8, 16, 6.3, 97)
    alto, baixo = g["posicoes"][0][0]
    assert alto == pytest.approx((0.05615, 0.14685), abs=1e-9)
    assert baixo == pytest.approx((0.05615 + 0.41 * 0.503871, 0.14685 - 0.41 * 0.863779), abs=1e-6)
    assert g["ancorado"] == pytest.approx(0.2423, abs=1e-4) and g["lb_nec"] == pytest.approx(0.1343, abs=1e-4)
    assert p.marca == len(arm.pecas)                       # no fim: as marcas das outras posições não mudam


@pytest.mark.parametrize("extra", [{"degraus_com_espelho": True}, {"tipo": "Balanço"}])
def test_sem_triangulo_nao_tem_ligacao(extra):
    esc, ap, par, c = _caso(**extra)
    arm = el.armar(esc, c, par, ap, 25.0)
    assert "ligacao" not in arm.geo and not [p for p in arm.pecas if p.familia == "degrau ligação"]


@pytest.mark.parametrize("cs", [{"ai": 0, "as": 0}, {}, {"ai": 2, "as": 2}])
@pytest.mark.parametrize("b,viga", [(1.15, (0.20, 0.40)), (1.50, (0.15, 0.40)), (1.00, (0.14, 0.30)), (2.00, (0.30, 0.60))])
def test_3d_sem_conflito(cs, b, viga):
    esc, ap, par, c = _caso(cs, largura=b, viga_b=viga[0], viga_h=viga[1])
    arm = el.armar(esc, c, par, ap, 25.0)
    barras, hosp, cont = cl.barras_escada_viga(arm, ap)
    m = f"N{arm.peca('degrau ligação').marca}#"
    assert len([x for x in barras if x.id.startswith(m)]) == arm.peca("degrau ligação").quantidade
    assert [o for o in oc.verificar(barras, hosp, cont) if any(i.startswith(m) for i in o.ids)] == []


def test_placa_grossa_e_piso_curto():
    """Placa de 15 e piso de 25: nos degraus com outro à frente a perna segue no concreto dele e cabem os 2 U."""
    esc, ap, par, c = _caso({"ai": 0, "as": 0, "p": 25}, espessura=0.15)
    g = el.armar(esc, c, par, ap, 25.0).geo["ligacao"]
    assert g["atende"] and all(len(d) == g["n_u"] for d in g["posicoes"]) and len(g["posicoes"]) == 8


def test_sem_espaco_o_detalhe_sai_e_a_memoria_acusa(monkeypatch):
    monkeypatch.setattr(ev, "_dist_segmentos", lambda *a: 0.0)
    esc, ap, par, c = _caso()
    doc = ea.novo(ea.DadosEscada(esc, c, par, 1, ap, 25.0))
    v = {x.nome: x for x in memorias.memoria_do_documento(doc).verificacoes()}
    assert v["Armadura de ligação por ramo"].situacao == me.NAO_ATENDE
    arm = el.armar(esc, c, par, ap, 25.0)
    assert not [p for p in arm.pecas if p.familia == "degrau ligação"]
    assert cl.barras_escada_viga(arm, ap)[0]


@pytest.mark.parametrize("neg,lig", [(6.3, 6.3), (6.3, 8.0), (10.0, 6.3)])
def test_3d_outras_bitolas(neg, lig):
    esc, ap, par, c = _caso()
    par = dataclasses.replace(par, bitola_negativa=neg, bitola_ligacao=lig)
    arm = el.armar(esc, c, par, ap, 25.0)
    barras, hosp, cont = cl.barras_escada_viga(arm, ap)
    m = f"N{arm.peca('degrau ligação').marca}#"
    assert [o for o in oc.verificar(barras, hosp, cont) if any(i.startswith(m) for i in o.ids)] == []


def test_distribuicao_do_degrau_nao_cruza_a_perna():
    esc, ap, par, c = _caso()
    arm = el.armar(esc, c, par, ap, 25.0)
    arm.geo["k_dist"] = 3
    yl = 0.10 - 0.025
    ys = ev.ys_distribuicao(arm, -yl, yl)                  # as de fora cairiam nas pernas: encostam por fora
    assert ys == pytest.approx([-(yl + 0.0063 + ev.FOLGA), 0.0, yl + 0.0063 + ev.FOLGA])


def test_viga_baixa_sobe_a_ligacao_ou_acusa():
    """Viga de 12 × 20: não cabe a ancoragem com 2 U ø6,3; o arranjo reforça e, sem saída, a memória diz «Não atende»."""
    from estructo.aplicacoes import memoria_escada_viga as mev
    esc, ap, par, c = _caso(largura=1.6, viga_b=0.12, viga_h=0.20)
    g = el.armar(esc, c, par, ap, 25.0).geo["ligacao"]
    assert g["n_u"] > 2 or g["bitola"] > 6.3
    sits = [v.situacao for v in mev.ligacao(g).blocos]
    assert (me.NAO_ATENDE in sits) == (not g["atende"])


def test_memoria_do_documento():
    esc, ap, par, c = _caso()
    m = memorias.memoria_do_documento(ea.novo(ea.DadosEscada(esc, c, par, 1, ap, 25.0)))
    v = {x.nome: x for x in m.verificacoes()}
    a, b = v["Armadura de ligação por ramo"], v["Ancoragem da ligação na viga"]
    assert (a.solicitante, a.resistente, a.situacao) == (pytest.approx(0.35634, abs=1e-5), pytest.approx(0.62345, abs=1e-5),
                                                         me.ATENDE)
    assert (b.solicitante, b.resistente) == (pytest.approx(13.43, abs=0.01), pytest.approx(24.23, abs=0.01))
