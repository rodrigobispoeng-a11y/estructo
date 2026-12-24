"""AUD (24/12/2026): o estribo do dente do muro sai do dimensionamento (D-270) e o croqui dele fica fora da base.

Conta à mão, muro de 3,0 m, dente de 0,30 × 0,30 m sob o fuste, 1,0 m de solo à frente, C25, CA-50, cobrimento de 5 cm:
- o momento do passivo é pequeno e governa a mínima: 0,15 %·30 = 4,50 cm²/m (NBR 6118:2023, 17.3.5.2.1);
- U de baixo Ø10 c/15. Candidatas: Ø10 c/15 = 5,24 cm²/m (mesmo passo do U) e Ø8 c/10 = 5,03 cm²/m;
- ancoragem do ramo na base (9.4.2.5, com gancho, α = 0,7): fctd = 0,7·0,3·25^(2/3)/1,4 = 1,2825 MPa,
  fbd = 2,25·1,2825 = 2,886 MPa, ℓb = Ø/4·434,8/2,886 = 37,67 Ø; 0,7·ℓb = 26,4 cm (Ø10) e 21,1 cm (Ø8);
- trecho reto na base de 30 cm, descontados cobrimento, U de cima (Ø10), distribuição (Ø6,3), Ø e o raio do pino:
  Ø10: 30 − 5 − 1 − 0,63 − 1 − 1,5 = 20,9 cm < 26,4; Ø8: 30 − 5 − 1 − 0,63 − 0,8 − 1,2 = 21,4 cm ≥ 21,1 → Ø8 c/10;
- na base de 50 cm o Ø10 cabe (40,9 cm) e ganha pelo passo igual ao do U de baixo → Ø10 c/15.
"""
from __future__ import annotations

import pytest

from estructo.aplicacoes import do_modelo as dm
from estructo.aplicacoes import muro as am
from estructo.aplicacoes import muro_desenho as md
from estructo.fundacoes.muros import calculadora as cal
from estructo.fundacoes.muros import central as mc
from estructo.fundacoes.muros import dimensionamento as di
from estructo.modelo import Projeto
from estructo.modelo.muros import BarrasMuro


def _muro(altura_base=0.30):
    ed, _p, m = cal.modelo(cal.DadosMuroIsolado(tensao_admissivel=200.0))
    m.dente, m.dente_altura, m.dente_largura, m.dente_posicao = True, 0.30, 0.30, float(m.ponta)
    m.solo_frente, m.passivo, m.altura, m.largura_base, m.altura_base = 1.0, True, 3.0, 1.8, altura_base
    return m, mc.calcular_muro(Projeto(edificios=[ed]), ed, m)


@pytest.fixture(scope="module")
def caso():
    return _muro()


def _trechos(r, **reforco):
    s = r.dimensionamento.etapas[0].trecho
    return [dict(s, reinforcement=dict(s["reinforcement"], **reforco))]


def test_estribo_do_dente_sai_do_calculo(caso):
    m, r = caso
    assert r.dimensionamento.etapas[0].trecho["materials"]["fck"] == 25.0
    assert r.dimensionamento.arranjo.base_inferior == BarrasMuro(10.0, 0.15)
    assert r.dimensionamento.arranjo.dente == BarrasMuro(8.0, 0.10)
    flexao = next(c for c in r.dimensionamento.etapas[0].checks if c["verificacao"] == "Flexão do dente")
    assert flexao["estado"] == "Atende" and flexao["As_nec"] * 1e4 == pytest.approx(4.50)
    det = am.detalhar_trecho(dm.dados_do_muro(m, r), 10.0)
    assert [(p.phi, p.espacamento) for p in det.posicoes if p.papel == "dente"] == [(8.0, 0.10)]
    assert not any("ente" in x for x in det.pendencias)


def test_passo_do_u_quando_a_barra_ancora(caso):
    _m, r = caso
    (s,) = _trechos(r, base_bottom=dict(diameter=10.0, spacing=0.15))
    s["section"] = dict(s["section"], base_height=0.50)
    assert di.estribo_do_dente([s]) == (dict(diameter=10.0, spacing=0.15), True)


def test_sem_bitola_que_atenda_avisa_e_sem_dente_nao_ha_estribo(caso):
    _m, r = caso
    # só a Ø6,3: a menor distância, 10 cm, dá 3,12 cm²/m < 4,50
    assert di.estribo_do_dente(_trechos(r), (6.3,)) == (dict(diameter=6.3, spacing=0.10), False)
    (s,) = _trechos(r)
    s["section"] = dict(s["section"], key=dict(s["section"]["key"], enabled=False))
    assert di.estribo_do_dente([s]) == (None, True)


def test_croqui_do_dente_fora_da_base(caso):
    """O croqui do estribo e a chamada dele à direita da ponta da base na seção de armação."""
    m, r = caso
    d = dm.dados_do_muro(m, r)
    from estructo.desenho import ferro_desenho as fdz
    from estructo.desenho.fonte_romans import largura_do_texto
    doc = md.documento(d, 0)
    secoes = [o.primitiva for o in doc.objetos if o.nivel == md.N_SECAO and o.primitiva is not None
              and o.primitiva.tipo == "Polilinha"]
    direita = max(x for p in secoes for x, _y in p.pontos)
    croqui = [o.ferro for o in doc.objetos if o.ferro is not None and o.ferro.esquematico]
    assert len(croqui) == 1
    rep = fdz.representacao(croqui[0], doc.escala, md.FORMATO)
    mm = doc.escala / 1000.0
    esquerda = min([x for x, _y in croqui[0].pontos]
                   + [t.pontos[0][0] - largura_do_texto(t.texto, t.altura_texto) * mm / 2 for t in rep.textos])
    assert esquerda > direita


@pytest.mark.parametrize("posicao", [0.0, 0.30, 0.90])
def test_contorno_da_secao_une_o_dente_a_base(posicao):
    """Pedido do Eng. Rodrigo (24/12/2026): sem linha separando o dente da base. O contorno é um só, com a mesma área das partes
    (base 1,20 × 0,30, fuste 0,20 × 2,70 e dente 0,30 × 0,30 = 0,99 m²), e nenhum lado passa pela junta em y = 0."""
    from estructo.modelo import muros as mu
    m = cal.modelo(cal.DadosMuroIsolado(tensao_admissivel=200.0))[2]
    m.altura, m.altura_base, m.largura_base, m.ponta, m.espessura_topo, m.espessura_base = 3.0, 0.30, 1.20, 0.30, 0.20, 0.20
    m.dente, m.dente_altura, m.dente_largura, m.dente_posicao = True, 0.30, 0.30, posicao
    pts = mu.contorno_secao(m)
    assert mu._area(pts) == pytest.approx(0.99) == mu.area_secao(m)
    juntas = [(p, q) for p, q in zip(pts, pts[1:] + pts[:1]) if p[1] == q[1] == 0.0]
    assert all(max(p[0], q[0]) <= posicao + 1e-9 or min(p[0], q[0]) >= posicao + 0.30 - 1e-9 for p, q in juntas)
    m.dente = False
    assert mu.contorno_secao(m) == mu.poligonos_secao(m)["concreto"]


def test_prancha_e_3d_sem_linha_entre_o_dente_e_a_base(caso):
    """O dente (0,30 × 0,30) sob o fuste: na forma e na armação, o contorno do concreto é uma polilinha só, e o 3D, um sólido só."""
    from estructo.modelo import muros as mu
    m, r = caso
    doc = md.documento(dm.dados_do_muro(m, r), 0)
    secoes = [o.primitiva.pontos for o in doc.objetos if o.nivel == md.N_SECAO and o.primitiva is not None
              and o.primitiva.tipo == "Polilinha"]
    assert len(secoes) == 2 and all(len(p) == len(mu.contorno_secao(m)) for p in secoes)
    assert len(mu.malha(m, 0.0)) == 1


def _cotas_de_baixo(m, r):
    """{y (m) da fileira: [textos da esquerda para a direita]} das cotas horizontais abaixo da base."""
    d = dm.dados_do_muro(m, r)
    filas = {}
    for o in md.documento(d, 0).objetos:
        c = o.anotacao
        if c is not None and c.tipo == "Cota alinhada" and c.pontos[0][1] == c.pontos[1][1] <= 0.0:
            filas.setdefault(round(c.pontos[2][1], 4), []).append((c.pontos[0][0], c.texto))
    return {y: [t for _x, t in sorted(v)] for y, v in sorted(filas.items(), reverse=True)}


def test_uma_fileira_de_cotas_a_menos_com_o_dente_na_face_do_fuste(caso):
    """Pedido do Eng. Rodrigo (24/12/2026): sem a segunda linha de cotas (30, 20, 130). O dente começa na face do fuste, que já tem
    a espessura cotada no topo. Em 1:25, t = 0,05 m: fileiras a 2,5 t e a 5 t do fundo do dente (−0,30): −0,425 e −0,55."""
    m, r = caso
    assert _cotas_de_baixo(m, r) == {-0.425: ["30", "30", "120"], -0.55: ["180"]}


@pytest.mark.parametrize("campo, valor", [("dente_posicao", 1.0), ("espessura_base", 0.25)])
def test_fileira_do_fuste_fica_quando_so_ela_da_a_medida(caso, campo, valor):
    """Dente longe do fuste (a ponta só está nela) ou fuste mais grosso no pé que no topo: as três fileiras ficam."""
    import copy
    m, r = copy.deepcopy(caso)
    setattr(m, campo, valor)
    filas = _cotas_de_baixo(m, r)
    assert len(filas) == 3 and list(filas.values())[1][0] == "30"
