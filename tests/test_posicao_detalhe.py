"""BIM.8 (28/11/2026): posição do detalhe no modelo gravada no documento, usada pelo IFC no lugar do encaixe pela caixa."""
import math

import numpy as np
import pytest

from estructo.bim import posicao_detalhe as pd
from estructo.modelo import elementos as el


def test_sistema_local_da_sapata_e_da_escada_calculo_manual():
    """Sapata em (2; 3), girada 90°, h = 0,60 e topo 0,10 abaixo da planta: z do fundo = −0,10 − 0,60 = −0,70.
    Escada do pé (1; 1) ao topo (1; 5) (subida em +y), largura 1,20, desnível 2,88: n (à esquerda) = (−1; 0), origem
    = pé − n·0,60 = (1,60; 1,00), ângulo 90°, z = −2,88."""
    s = el.Sapata(nome="S1", origem=(2.0, 3.0), angulo=math.pi / 2, altura=0.60, desnivel_topo=0.10)
    p = pd.posicao_do_elemento("sapata", s)
    assert (p["x"], p["y"], p["angulo"], p["z"]) == pytest.approx((2.0, 3.0, math.pi / 2, -0.70))
    e = el.Escada(nome="E1", pontos=[(1.0, 1.0), (1.0, 5.0)], largura=1.2, desnivel_inicio=2.88)
    p = pd.posicao_do_elemento("escada", e)
    assert (p["x"], p["y"], p["angulo"], p["z"]) == pytest.approx((1.6, 1.0, math.pi / 2, -2.88))


def _exemplo():
    from estructo.modelo import arquivo
    return arquivo.abrir("exemplos/Edificio-exemplo-completo" + arquivo.EXTENSAO)


def test_posicao_gravada_bate_com_o_encaixe_pela_caixa_nas_fundacoes():
    """Oráculo independente: o encaixe pela caixa dos hospedeiros contra o sólido do 3D (BIM.2b, outro caminho) dá a
    mesma origem e o mesmo giro que o sistema local do elemento, em todas as sapatas e blocos do exemplo (S7 girada)."""
    from estructo.bim.exportar_ifc import _caixa_hospedeiros, transformacao_por_caixas
    from estructo.cena3d import Cena3D
    from estructo.colisao import colocacao as co
    e = _exemplo().edificios[0]
    cena = Cena3D()
    cena.carregar(e)
    docs = [d for d in e.documentos if (d.aplicacao or {}).get("tipo") in ("sapata", "bloco")]
    pd.gravar_posicoes(e, docs)
    assert len(docs) >= 9
    for d in docs:
        p, = d.posicao_modelo["elementos"]
        ps = [q for q in cena.exibidos.values() if q.elemento_id == p["id"] and q.tipo != "Estaca"]
        pts = np.array([(x, y, z) for q in ps for x, y in q.contorno for z in (q.z0, q.z1)])
        ang, origem = transformacao_por_caixas(_caixa_hospedeiros(co.do_documento(d).hospedeiros),
                                               (pts.min(axis=0), pts.max(axis=0)))
        pav = next(v for v in e.pavimentos if any(s.id == p["id"] for s in (*v.sapatas, *v.blocos)))
        cota = e.instancias_de(pav.id)[0].cota
        assert (p["x"], p["y"], cota + p["z"]) == pytest.approx(tuple(origem), abs=1e-6), d.nome
        assert math.remainder(p["angulo"] - ang, 2 * math.pi) == pytest.approx(0.0, abs=1e-9), d.nome


def test_documento_grava_e_rele_a_posicao():
    from estructo.desenho import documento as dd
    doc = dd.DocumentoDesenho(nome="S1", posicao_modelo={"elementos": [
        {"id": "a", "x": 1.0, "y": 2.0, "angulo": 0.5, "z": -1.6}]})
    assert dd.de_dict(dd.para_dict(doc)).posicao_modelo == doc.posicao_modelo
    assert dd.de_dict({k: v for k, v in dd.para_dict(dd.DocumentoDesenho()).items()}).posicao_modelo == {}


def test_ifc_usa_a_posicao_gravada_e_avisa_elemento_que_mudou_de_lugar():
    """S4 detalhada em (0; 5); depois o elemento vai 0,50 m em x no modelo. As barras seguem a posição GRAVADA
    (do detalhe) e o aviso pede refazer o detalhe."""
    from estructo.bim.dxf_3d import nomes_dos_elementos
    from estructo.bim.exportar_ifc import barras_do_edificio
    from estructo.cena3d import Cena3D
    e = _exemplo().edificios[0]
    doc = next(d for d in e.documentos if d.nome == "S4")
    pd.gravar_posicoes(e, [doc])
    s4 = next(s for v in e.pavimentos for s in v.sapatas if s.nome == "S4")
    cena = Cena3D()
    cena.carregar(e)
    antes, _ = barras_do_edificio(e, list(cena.exibidos.values()), nomes_dos_elementos(e))
    s4.origem = (s4.origem[0] + 0.5, s4.origem[1])
    cena = Cena3D()
    cena.carregar(e)
    depois, avisos = barras_do_edificio(e, list(cena.exibidos.values()), nomes_dos_elementos(e))
    assert any(a.startswith("S4: o elemento mudou de lugar") for a in avisos)
    pa = [b.pontos for b in antes if b.elemento_id == s4.id]
    pb = [b.pontos for b in depois if b.elemento_id == s4.id]
    assert pa and np.allclose(np.asarray(pa[0]), np.asarray(pb[0]))


def test_sistema_local_do_pilar_calculo_manual():
    """BIM.8b. Pilar 20 × 40 em (2; 3), girado 90°, inserção «Centro»: o detalhe (`colocacao.barras_pilar`) tem x ao
    longo de b, y ao longo de h, o eixo na origem e z na cota do edifício, então origem = (2; 3; 0), ângulo 90°. Uma
    barra no canto local (+0,05; +0,15) vai a (2 − 0,15; 3 + 0,05) = (1,85; 3,05): x·cos − y·sen, x·sen + y·cos."""
    from estructo.bim.exportar_ifc import barras_da_colocacao
    from estructo.colisao import barra3d as b3
    p = el.Pilar(nome="P1", x=2.0, y=3.0, angulo=math.pi / 2)
    p.lances = [el.LancePilar(pavimento_id="t", b=0.2, h=0.4)]
    pos = pd.posicao_do_elemento("pilar", p)
    assert (pos["x"], pos["y"], pos["angulo"], pos["z"]) == pytest.approx((2.0, 3.0, math.pi / 2, 0.0))
    barra = b3.Barra3D("N1#1", ((0.05, 0.15, 0.0), (0.05, 0.15, 3.0)), bitola=12.5, marca="1", elemento="pilar")
    r, = barras_da_colocacao([barra], "t", (pos["x"], pos["y"], pos["z"]), pos["angulo"])
    assert np.asarray(r.pontos)[:, :2] == pytest.approx(np.array([[1.85, 3.05], [1.85, 3.05]]), abs=1e-9)


def test_pilares_igualados_saem_no_ifc_dentro_da_secao_de_cada_um():
    """BIM.8b no edifício-exemplo: «P1=P4=P9 Lances 1 - 6» (20 × 40, ângulo 0) tem as barras do detalhe em P1, P4 e P9.
    Oráculo independente do detalhe: a seção de cada pilar no modelo (x ± 0,10, y ± 0,20 em torno do ponto de
    inserção «Centro»); toda barra acima do pé (−1,00) fica dentro dela em planta, o arranque abaixo dele fica na altura
    da sapata ou do bloco do modelo sob o pilar, e a barra de cada lance vai para o andar desse lance pela cota
    do seu pé (o lance «Tipo 1» nasce em 0,00 no Térreo, os do Tipo de 3,00 em diante)."""
    from estructo.bim.dxf_3d import nomes_dos_elementos
    from estructo.bim.exportar_ifc import barras_do_edificio
    from estructo.cena3d import Cena3D
    e = _exemplo().edificios[0]
    cena = Cena3D()
    cena.carregar(e)
    barras, avisos = barras_do_edificio(e, list(cena.exibidos.values()), nomes_dos_elementos(e))
    por_nome = {p.nome: p for p in e.pilares}
    tipo = next(v.id for v in e.pavimentos if v.nome == "Tipo")
    for nome in ("P1", "P4", "P9", "P12"):
        p = por_nome[nome]
        das = [b for b in barras if b.elemento_id == p.id]
        assert len(das) > 100, nome
        pts = np.array([q for b in das for q in b.pontos])
        no_pilar = pts[pts[:, 2] >= -1.0 - 1e-6]
        assert (np.abs(no_pilar[:, 0] - p.x) <= 0.10 + 1e-6).all(), nome
        assert (np.abs(no_pilar[:, 1] - p.y) <= 0.20 + 1e-6).all(), nome
        # abaixo do pé do pilar (−1,00): o arranque, dentro da fundação do modelo logo abaixo (sapata ou bloco)
        arranque = pts[pts[:, 2] < -1.0 - 1e-6]
        fund = [q for q in cena.exibidos.values() if q.tipo in ("Sapata", "Bloco")
                and min(c[0] for c in q.contorno) <= p.x <= max(c[0] for c in q.contorno)
                and min(c[1] for c in q.contorno) <= p.y <= max(c[1] for c in q.contorno)]
        assert len(arranque) and fund, nome
        # na altura da fundação (o gancho do arranque vai para fora na diagonal, D-388: na sapata de divisa do P1 ele
        # passa da face da sapata em planta, o que é do detalhe e não da posição; ver D-930)
        assert (arranque[:, 2] >= min(q.z0 for q in fund) - 1e-6).all(), nome
        do_tipo = [b for b in das if 3.0 - 1e-6 <= min(q[2] for q in b.pontos) < 17.4]
        assert do_tipo and all(b.pavimento_id == tipo for b in do_tipo), nome
    assert not [a for a in avisos if a.startswith(("P1=", "P12"))]


def test_pilar_alterado_depois_do_detalhe_muda():
    """Lance com outra seção (20 × 40 → 20 × 50) ou lance a mais: o pilar mudou (o IFC avisa «refaça o detalhe»)."""
    base = {"id": "p", "x": 0.0, "y": 0.0, "angulo": 0.0, "z": 0.0, "cota": "edificio",
            "lances": [[-1.0, 0.0, 0.2, 0.4], [0.0, 3.0, 0.2, 0.4]]}
    assert not pd.mudou({"elementos": [base]}, {"elementos": [dict(base)]})
    assert pd.mudou({"elementos": [base]}, {"elementos": [{**base, "lances": [[-1.0, 0.0, 0.2, 0.5],
                                                                             [0.0, 3.0, 0.2, 0.4]]}]})
    assert pd.mudou({"elementos": [base]}, {"elementos": [{**base, "lances": base["lances"] + [[3.0, 5.88, 0.2, 0.4]]}]})
