"""G14V.8 (05/12/2026): armaduras de vigas e lajes no viewer e no IFC com armaduras (`exportar_ifc.barras_do_edificio`).

Antes: a viga era achada pelo NOME do documento, então só a 1ª «V1» do edifício recebia barras (o nome se repete de um
pavimento para o outro), a viga reta cujo detalhe passava do sólido mais que a folga (pilares largos) ficava sem barras
e as plantas de armação de lajes nunca eram posicionadas. Oráculos: cálculo manual em cada teste."""
from types import SimpleNamespace

import numpy as np
import pytest

from estructo.bim import exportar_ifc as ex
from estructo.colisao import barra3d as b3
from estructo.colisao import colocacao as co
from estructo.colisao import hospedeiro as hp


def _solido(eid, tipo, pav, oc, x0, y0, x1, y1, z0, z1):
    return SimpleNamespace(elemento_id=eid, tipo=tipo, pavimento_id=pav, ocorrencia=oc,
                           contorno=((x0, y0), (x1, y0), (x1, y1), (x0, y1)), z0=z0, z1=z1, id=f"{eid}:{oc}")


def _sem_posicao(monkeypatch):
    monkeypatch.setattr(ex, "_pela_posicao", lambda *a, **k: False)


def _viga_local(comprimento, b=0.2, h=0.5):
    """Colocação de uma viga reta no sistema do detalhe: x ao longo (0 a L), y na largura, z na altura; uma barra
    reta a 3 cm do fundo e do lado y = 0."""
    hosp = hp.Prisma("V1", ((0.0, 0.0), (b, 0.0), (b, h), (0.0, h)), comprimento, origem=(0.0, 0.0, 0.0),
                     eixo_u=(0.0, 1.0, 0.0), eixo_v=(0.0, 0.0, 1.0))
    barra = b3.Barra3D("N1#1", ((0.0, 0.03, 0.03), (comprimento, 0.03, 0.03)), bitola=10.0, elemento="V1")
    return co.Colocacao([barra], [hosp], {}, origem="viga")


def test_vigas_de_mesmo_nome_em_pavimentos_diferentes_cada_uma_com_as_suas_barras(monkeypatch):
    """Dois documentos «V1» (Térreo e Tipo), cada um com o `viga_id` da sua viga. Sólidos 4,0 × 0,2 × 0,5 em
    x 0–4, y 0–0,2, z 2,5–3,0 (Térreo) e 5,5–6,0 (Tipo). Detalhe de 4,0 m sem giro: a barra (0; 0,03; 0,03)–(4;
    0,03; 0,03) vai a z = 2,53 na viga A e 5,53 na viga B. Pelo nome, as duas iam para a mesma viga."""
    _sem_posicao(monkeypatch)
    monkeypatch.setattr(co, "do_documento", lambda doc, **k: _viga_local(4.0))
    docs = [SimpleNamespace(nome="V1", aplicacao={"tipo": "viga", "viga_id": vid}, pavimento_id=pav)
            for vid, pav in (("A", "ter"), ("B", "tipo"))]
    solidos = [_solido("A", "Viga", "ter", 1, 0.0, 0.0, 4.0, 0.2, 2.5, 3.0),
               _solido("B", "Viga", "tipo", 1, 0.0, 0.0, 4.0, 0.2, 5.5, 6.0)]
    barras, avisos = ex.barras_do_edificio(SimpleNamespace(documentos=docs), solidos, {"A": "V1", "B": "V1"})
    assert not avisos
    por_viga = {b.elemento_id: b for b in barras}
    assert set(por_viga) == {"A", "B"}
    assert np.asarray(por_viga["A"].pontos) == pytest.approx(np.array([(0.0, 0.03, 2.53), (4.0, 0.03, 2.53)]))
    assert np.asarray(por_viga["B"].pontos) == pytest.approx(np.array([(0.0, 0.03, 5.53), (4.0, 0.03, 5.53)]))


def test_viga_reta_com_detalhe_maior_que_a_folga_vai_pelo_eixo(monkeypatch):
    """Reservatório V2 do edifício-exemplo: eixo de (4,5; 10,5) a (9,5; 10,5) (Le = 5,0), sólido recortado nos pilares
    de 4,75 a 9,25 (4,5 m), detalhe de face externa a face externa com Ld = 5,5 (1,0 m a mais, acima da folga de
    0,8). Pelo eixo (centros alinhados): s = x − Ld/2 + Le/2 → a ponta x = 0 vai a s = −0,25, x = 4,25 no mundo, e
    x = 5,5 a 9,75; y = 0,03 fica a 0,03 − 0,10 = −0,07 do eixo, à esquerda (normal +y): y = 10,5 − 0,07 = 10,43;
    z = fundo do sólido 21,48 + 0,03 = 21,51."""
    _sem_posicao(monkeypatch)
    monkeypatch.setattr(co, "do_documento", lambda doc, **k: _viga_local(5.5))
    doc = SimpleNamespace(nome="V2", aplicacao={"tipo": "viga", "viga_id": "V"}, pavimento_id="res")
    viga = SimpleNamespace(id="V", pontos=[(4.5, 10.5), (9.5, 10.5)])
    ed = SimpleNamespace(documentos=[doc], pavimentos=[SimpleNamespace(id="res", vigas=[viga])])
    solidos = [_solido("V", "Viga", "res", 1, 4.75, 10.4, 9.25, 10.6, 21.48, 21.98)]
    barras, avisos = ex.barras_do_edificio(ed, solidos, {"V": "V2"})
    assert not avisos
    assert len(barras) == 1
    assert np.asarray(barras[0].pontos) == pytest.approx(np.array([(4.25, 10.43, 21.51), (9.75, 10.43, 21.51)]))


def _planta_de_lajes():
    """Planta positiva com L1 e L2 em x, y do modelo e o topo das lajes em z = 0 (D-552)."""
    barras = [b3.Barra3D("N1#1", ((0.1, 1.0, -0.09), (4.4, 1.0, -0.09)), bitola=6.3, marca=1, elemento="L1"),
              b3.Barra3D("N2#1", ((5.0, 1.0, -0.09), (8.0, 1.0, -0.09)), bitola=8.0, marca=2, elemento="L2")]
    return co.Colocacao(barras, [], {}, origem="laje", editavel=False)


def test_planta_de_lajes_sobe_ate_o_topo_de_cada_laje_em_cada_ocorrencia(monkeypatch):
    """L1 no Tipo, repetido 2 vezes: sólidos com topo 3,00 e 5,88. A barra a z = −0,09 da planta vai a 2,91 e 5,79,
    em x e y do modelo (sem giro nem translação em planta). L2 sem sólido no 3D: barras de fora, com aviso."""
    _sem_posicao(monkeypatch)
    monkeypatch.setattr(co, "do_documento", lambda doc, **k: _planta_de_lajes())
    doc = SimpleNamespace(nome="Tipo - Armadura positiva", pavimento_id="tipo",
                          aplicacao={"tipo": "laje", "lajes_3d": [{"id": "l1", "nome": "L1"}, {"id": "l2", "nome": "L2"}]})
    solidos = [_solido("l1", "Laje", "tipo", 1, 0.0, 0.0, 4.5, 5.0, 2.88, 3.00),
               _solido("l1", "Laje", "tipo", 2, 0.0, 0.0, 4.5, 5.0, 5.76, 5.88)]
    barras, avisos = ex.barras_do_edificio(SimpleNamespace(documentos=[doc]), solidos, {"l1": "L1", "l2": "L2"})
    assert np.asarray(sorted(b.pontos for b in barras)) == pytest.approx(np.array([
        [(0.1, 1.0, 2.91), (4.4, 1.0, 2.91)], [(0.1, 1.0, 5.79), (4.4, 1.0, 5.79)]]))
    assert {(b.elemento_id, b.posicao, b.bitola) for b in barras} == {("l1", "N1 positiva", 6.3)}
    assert len({b.chave for b in barras}) == 2
    doc.aplicacao["face"] = "superior"            # a negativa numera de novo a partir de N1
    barras, _ = ex.barras_do_edificio(SimpleNamespace(documentos=[doc]), solidos, {"l1": "L1", "l2": "L2"})
    assert {b.posicao for b in barras} == {"N1 negativa"}
    assert avisos == ["Tipo - Armadura positiva: L2 sem sólido no 3D, barras de fora"]


def test_nervurada_vai_ao_topo_da_capa_e_detalhe_sem_planta_nao_avisa(monkeypatch):
    """Nervurada: dois sólidos «Laje» na ocorrência (nervuras até 2,95, capa até 3,00): o topo é 3,00 (o maior z1).
    O detalhe da mesa da nervurada (sem planta de armação, `ValueError` do 3D) não tem barras nem aviso."""
    _sem_posicao(monkeypatch)
    doc = SimpleNamespace(nome="Tipo - Armadura positiva", pavimento_id="tipo",
                          aplicacao={"tipo": "laje", "lajes_3d": [{"id": "l1", "nome": "L1"}]})
    mesa = SimpleNamespace(nome="Tipo - Armadura de mesa", pavimento_id="tipo",
                           aplicacao={"tipo": "laje", "lajes_3d": [{"id": "l1", "nome": "L1"}]})

    def colocacao(d, **k):
        if d is mesa:
            raise ValueError("este detalhe não tem planta de armação")
        return _planta_de_lajes()
    monkeypatch.setattr(co, "do_documento", colocacao)
    solidos = [_solido("l1", "Laje", "tipo", 1, 0.0, 0.0, 4.5, 5.0, 2.70, 2.95),
               _solido("l1", "Laje", "tipo", 1, 0.0, 0.0, 4.5, 5.0, 2.95, 3.00)]
    barras, avisos = ex.barras_do_edificio(SimpleNamespace(documentos=[doc, mesa]), solidos, {"l1": "L1"})
    assert len(barras) == 1
    assert np.asarray(barras[0].pontos) == pytest.approx(np.array([(0.1, 1.0, 2.91), (4.4, 1.0, 2.91)]))
    assert avisos == ["Tipo - Armadura positiva: L2 sem sólido no 3D, barras de fora"]
