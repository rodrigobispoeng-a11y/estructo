"""K.3d7a: seção T das vigas na grelha (critério `grelha_secao_t`, como a inércia T da grelha do TQS: na seção da barra
de viga do .GRE, a inércia à flexão é a da seção T e a torção a da alma retangular).

Caso base de `test_grelha_pavimento._caso`: laje maciça de 12 cm, 4,00 × 2,50 m, vigas 20 × 50 nos eixos x = 0 e 4,
y = 0 e 2,5, pilares 20 × 20 nos cantos. A mesa sai da mesma regra do pórtico (NBR 6118, item 14.6.2.2; D-53).

Oráculos à mão:
- V1 (y = 0, de x = 0 a 4), laje só do lado +y. Apoios nos centros dos pilares (x = 0 e 4), sem continuidade:
  a = ℓ = 4,00 e 0,1·a = 0,40. Distância livre até a V2 (faces y = 0,1 e 2,4): b2 = 2,30, 0,5·b2 = 1,15.
  Aba b1 = min(0,40; 1,15) = 0,40, espessura 0,12. Alma A1 = 0,20 × 0,50 = 0,10 (centro a 0,25 do topo), aba
  A2 = 0,40 × 0,12 = 0,048 (a 0,06): A = 0,148; zc = (0,025 + 0,00288)/0,148 = 0,1883784;
  Iy = 0,2·0,5³/12 + 0,10·(0,25 − zc)² + 0,40·0,12³/12 + 0,048·(zc − 0,06)² = 3,3117441e-3 m⁴.
- V3 (x = 0, de y = 0 a 2,5): a = 2,50, 0,1·a = 0,25; b2 = 3,8 (0,5·b2 = 1,9). Aba 0,25:
  A = 0,10 + 0,03 = 0,13; zc = (0,025 + 0,0018)/0,13 = 0,2061538; Iy = 2,9524103e-3 m⁴.
- Torção: a da alma 20 × 50 (como no TQS, que mantém a da seção retangular nas barras de viga da grelha).
"""
import pytest

from estructo.geometria import secoes as sec
from estructo.modelo import Criterio
from tests.test_grelha_pavimento import _caso, _de_tipo, _gerar


def _secoes_das_vigas(s, viga):
    secoes = {x.id: x for x in s.secoes}
    return [secoes[b.secao_id] for b in _de_tipo(s, "grelha_viga") if b.origem[0].elemento_id == viga.id]


def _vigas(cob):
    return {v.nome: v for v in cob.vigas}


def test_inercia_t_das_vigas_na_grelha():
    proj, ed, cob, _laje = _caso()
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    vigas = _vigas(cob)
    j_alma = sec.propriedades("retangular", {"b": 0.20, "h": 0.50}).j
    for nome, iy, area in (("V1", 3.3117441441441442e-3, 0.148), ("V3", 2.9524102564102567e-3, 0.13)):
        secoes = _secoes_das_vigas(s, vigas[nome])
        assert secoes, nome
        for x in secoes:
            assert x.forma == "T"
            assert x.iy == pytest.approx(iy, rel=1e-9)
            assert x.area == pytest.approx(area, rel=1e-12)
            assert x.j == pytest.approx(j_alma, rel=1e-12)
    assert not any("seção T" in d.mensagem and "não aplicados" in d.mensagem for d in s.diagnosticos)


def test_criterio_desligado_volta_a_secao_retangular():
    proj, ed, cob, _laje = _caso()
    proj.criterios.append(Criterio("grelha_secao_t", 0.0, "edifício", ed.id))
    s = _gerar(proj, ed, cob)
    for x in _secoes_das_vigas(s, _vigas(cob)["V1"]):
        assert x.forma == "Retangular" and x.iy == pytest.approx(0.20 * 0.50 ** 3 / 12, rel=1e-12)


def test_secao_t_da_grelha_independe_do_criterio_do_portico():
    """`portico_secao_t` = 0 tira a mesa do pórtico, não da grelha: cada modelo tem o seu critério."""
    proj, ed, cob, _laje = _caso()
    proj.criterios.append(Criterio("portico_secao_t", 0.0, "edifício", ed.id))
    s = _gerar(proj, ed, cob)
    assert all(x.iy == pytest.approx(3.3117441441441442e-3, rel=1e-9)
               for x in _secoes_das_vigas(s, _vigas(cob)["V1"]))


def test_viga_sem_laje_ao_lado_fica_retangular():
    """Sem laje na planta, a viga não tem mesa: seção retangular."""
    proj, ed, cob, laje = _caso()
    cob.lajes.remove(laje)
    s = _gerar(proj, ed, cob)
    assert all(x.forma == "Retangular" for x in _secoes_das_vigas(s, _vigas(cob)["V1"]))


def test_portico_das_mesas_uma_vez_no_global_mesma_grelha(monkeypatch):
    """PG.7 (28/11/2026): dentro de `mesas_guardadas()` (o processamento global), o pórtico das mesas sai uma vez por
    edifício e critérios; a grelha gerada é a mesma (mesmo hash) que fora do contexto. Mudou o critério, gera de novo."""
    from estructo.analitico import grelha, portico
    proj, ed, cob, _laje = _caso()
    fora = _gerar(proj, ed, cob)
    original, chamadas = portico.gerar, []
    monkeypatch.setattr(portico, "gerar", lambda p, e: chamadas.append(1) or original(p, e))
    with grelha.mesas_guardadas():
        a, b = _gerar(proj, ed, cob), _gerar(proj, ed, cob)
        assert len(chamadas) == 1
        proj.criterios.append(Criterio("grelha_espacamento_macica", 0.5, "edifício", ed.id))
        _gerar(proj, ed, cob)
        assert len(chamadas) == 2
    assert a.hash == b.hash == fora.hash
    _gerar(proj, ed, cob)                                         # fora do contexto: gera a cada chamada
    assert len(chamadas) == 3
