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
