"""S.3c (D-1056): viga ao lado de laje nervurada ou treliçada ganha a mesa colaborante com a espessura da CAPA, como a
grelha do TQS V26 faz na Cobertura nervurada do Mod-Padrão (conferência na pasta privada).

Conta à mão (mesma viga do `test_mesa_colaborante_de_um_lado_com_bordo_livre`, NBR 6118:2023 14.6.2.2): viga 15 × 50
de 5 m entre dois pilares (a = ℓ = 5,0), laje só do lado +y até y = 3 (b4 = 2,925): b3 = min(0,1·5,0; 2,925) = 0,50.
Laje nervurada de 25 cm (fôrma 21 + capa 4): mesa de 0,50 × 0,04.
- alma 0,15·0,50 = 0,075 m² (centro a 0,25 do topo); aba 0,50·0,04 = 0,02 m² (centro a 0,02);
- A = 0,095; zc = (0,075·0,25 + 0,02·0,02)/0,095 = 0,0191500/0,095 = 0,2015789;
- Iy = 0,15·0,5³/12 + 0,075·(0,25 − zc)² + 0,50·0,04³/12 + 0,02·(zc − 0,02)².
"""
import pytest

from estructo.analitico import portico
from estructo.modelo import Criterio
from estructo.modelo import elementos as el
from estructo.modelo.formas_nervura import FormaNervura

from test_portico_espacial import _portico_simples, _secao

FORMA = FormaNervura("Teste 21", "teste", "bidirecional", 0.21, 0.65, 0.51, 0.58, 0.65, 0.51, 0.58)


def _caso(tipo="Nervurada", capa=0.04):
    proj, ed, _p1, _p2, v1 = _portico_simples()
    laje = el.Laje("L1", tipo=tipo, contorno=[(0.0, 0.0), (5.0, 0.0), (5.0, 3.0), (0.0, 3.0)], espessura=0.21 + capa,
                   nervura=el.NervuraLaje(FORMA, capa, 0.0, 0.0))
    ed.pavimentos[1].lajes.append(laje)
    # D-1557: no pórtico a mesa da capa passou a ser opção (o pórtico do TQS deixa a viga retangular); a grelha segue
    # com ela pelo `grelha_mesa_capa_nervurada`. Estes oráculos conferem a mesa da capa, com o critério ligado
    proj.criterios.append(Criterio("portico_mesa_capa_nervurada", 1.0, "edifício", ed.id))
    # D-1965: estes oráculos são da regra da capa (b3 = 0,1·a, sem o limite de metade do vazio entre as nervuras,
    # conferido à parte no test_mesa_nervura_meio_vazio_d1965)
    proj.criterios.append(Criterio("portico_mesa_nervura_meio_vazio", 0.0, "edifício", ed.id))
    # D-2326b (16/12/2026): a treliçada deixa a viga retangular na rigidez da grelha (padrão 1); estes oráculos são da
    # mesa da capa inteira (área e inércia da T), com o critério desligado
    proj.criterios.append(Criterio("grelha_mesa_trelicada_retangular", 0.0, "edifício", ed.id))
    return proj, ed, v1


def test_mesa_da_nervurada_com_a_espessura_da_capa():
    proj, ed, v1 = _caso()
    s = portico.gerar(proj, ed)
    assert s.erros == []
    (bv,) = s.barras_de(v1.id)
    sec = _secao(s, bv)
    dims = dict(sec.dimensoes)
    assert sec.forma == "T"
    assert sorted((dims["b_esq"], dims["b_dir"])) == pytest.approx([0.0, 0.50])
    assert max(dims["hf_esq"], dims["hf_dir"]) == pytest.approx(0.04)
    zc = (0.075 * 0.25 + 0.02 * 0.02) / 0.095
    iy = 0.15 * 0.5 ** 3 / 12 + 0.075 * (0.25 - zc) ** 2 + 0.50 * 0.04 ** 3 / 12 + 0.02 * (zc - 0.02) ** 2
    assert sec.area == pytest.approx(0.095, rel=1e-12)
    assert sec.iy == pytest.approx(iy, rel=1e-9)
    assert "K2-MESA-TIPO" not in {d.codigo for d in s.diagnosticos}


def test_trelicada_tambem_pela_capa():
    proj, ed, v1 = _caso("Treliçada")
    s = portico.gerar(proj, ed)
    (bv,) = s.barras_de(v1.id)
    assert _secao(s, bv).area == pytest.approx(0.095, rel=1e-12)


def test_desnivel_maior_que_a_capa_fica_sem_mesa():
    """Laje rebaixada 5 cm com capa de 4 cm: a capa não encosta na
    viga (desnível 0,05 ≥ capa 0,04), então não há mesa desse lado, mesmo a laje tendo 25 cm."""
    proj, ed, v1 = _caso()
    ed.pavimentos[1].lajes[0].rebaixo = 0.05
    s = portico.gerar(proj, ed)
    (bv,) = s.barras_de(v1.id)
    assert _secao(s, bv).forma != "T"
    avisos = [d for d in s.diagnosticos if d.codigo == "K2-MESA-DESNIVEL"]
    assert avisos and "capa" in avisos[0].mensagem


def test_desnivel_menor_que_a_capa_mantem_a_mesa():
    # D-1856: a laje com o topo fora do da viga deixou de dar mesa por padrão (o TQS deixa a viga retangular); este
    # oráculo confere a mesa no topo com o critério `portico_mesa_laje_com_desnivel` ligado
    proj, ed, v1 = _caso()
    proj.criterios.append(Criterio("portico_mesa_laje_com_desnivel", 1.0, "edifício", ed.id))
    ed.pavimentos[1].lajes[0].rebaixo = 0.03
    s = portico.gerar(proj, ed)
    (bv,) = s.barras_de(v1.id)
    assert _secao(s, bv).forma == "T"


def test_sem_capa_fica_sem_mesa_com_aviso():
    proj, ed, v1 = _caso()
    ed.pavimentos[1].lajes[0].nervura = None
    s = portico.gerar(proj, ed)
    (bv,) = s.barras_de(v1.id)
    assert _secao(s, bv).forma != "T"
    assert "K2-MESA-TIPO" in {d.codigo for d in s.diagnosticos}


def test_d1557_portico_sem_mesa_ao_lado_da_nervurada_por_padrao():
    """D-1557 (FOR0001.POR do TQS V26 da OBRA-9 em Modelo IV × VIGAS/RELGER.LST): toda viga com a capa como espessura
    da mesa (Esp.LS 0,04) sai retangular no pórtico (V211 30/40: I2 = 0,4·0,30·0,40³/12 = 6,4e-4, seção 42); com o
    critério padrão, a viga deste caso fica retangular, com o aviso K2-MESA-TIPO."""
    proj, ed, v1 = _caso()
    proj.criterios = [c for c in proj.criterios if c.chave != "portico_mesa_capa_nervurada"]
    s = portico.gerar(proj, ed)
    (bv,) = s.barras_de(v1.id)
    sec = _secao(s, bv)
    assert sec.forma != "T"
    assert sec.iy == pytest.approx(0.15 * 0.5 ** 3 / 12, rel=1e-12)
    assert "K2-MESA-TIPO" in {d.codigo for d in s.diagnosticos}
