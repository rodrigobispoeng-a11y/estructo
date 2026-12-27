"""VI.11l5 (26/12/2026, D-4170): na viga de desnível cada laje maciça arma o negativo dela com o momento e a altura dela.

A barra de cada laje ancora na viga (D-1166) e não passa para a vizinha, mas as duas levavam o maior dos dois momentos com a altura útil
da laje mais fina. Com uma laje de 15 cm ao lado de um balanço rebaixado de 10 cm a conta não fechava e o pavimento inteiro ficava sem
armadura.

Oráculo à mão (NBR 6118:2023 17.2.2, retângulo de 1 m, C30 e CA-50, γc = 1,4 e γs = 1,15), Md = 27,20 kN·m/m, c = 2,5 cm, ø10:
- laje de 15 cm: d = 15 − 2,5 − 0,5 = 12,0 cm; 27,20 = 0,85·fcd·0,8x·(d − 0,4x) com 0,85·fcd = 18,214 MPa:
  14.571·x·(0,12 − 0,4x) = 27,20 → x = 0,016469 m; z = 0,11341 m; As = 27,20/(0,11341·43,478) = 5,516 cm²/m;
- laje de 10 cm: d = 10 − 2,5 − 0,25 = 7,25 cm (ø5). No limite x = 0,45·d = 3,2625 cm o momento é
  14.571·0,032625·(0,0725 − 0,01305) = 28,26 kN·m/m; com 40 kN·m/m, a laje não aceita armadura simples.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from estructo.lajes import dimensionamento as dm
from estructo.lajes import faixas as fxs
from estructo.lajes import memoria as mm
from estructo.lajes import processamento as lp
from estructo.modelo import Criterio
from estructo.modelo import elementos as el
from estructo.tqs.comparar_lajes import lajes_do_estructo

from test_fatia_laje_continuidade import caso_duas


def test_camada_do_desnivel_com_a_altura_da_propria_laje():
    par = dm.ParametrosLaje(fck=30.0, cobrimento=0.025, bitolas=(10.0,))
    cam = dm.dimensionar_no_desnivel(SimpleNamespace(h=0.15), "y0", 27.20, par)
    assert cam.d == pytest.approx(0.12) and cam.as_calc == pytest.approx(5.516, abs=0.005)
    assert cam.as_min == pytest.approx(0.0015 * 15 * 100)              # a mínima também é a dela
    assert cam.lado == "y0" and cam.na_viga_de_desnivel


@pytest.mark.parametrize("md", [40.0, 60.0])
def test_momento_que_nao_cabe_diz_a_laje_e_o_momento(md):
    """O motor de vigas acusava «armadura comprimida fora da zona comprimida», que não diz nada sobre a laje."""
    with pytest.raises(ValueError, match=f"Md = {md:.2f} kN·m/m não cabe na laje de h = 10 cm"):
        dm.as_flexao(md, 0.10, 0.0625, 30.0, 500.0)


def _desiguais(rebaixo, carga=12.0, hv=1.0, fim=6.0):
    """L1 de 15 cm com vão de 4,5 m, carregada; L2 de 10 cm com 1,5 m e só o peso próprio; vigas com a torção inteira: o negativo da L1 na V4 não cabe na L2."""
    proj, ed, ter = caso_duas(l=4.5, ly=5.0, hv=hv, h=0.15)
    l1, l2 = ter.lajes
    l1.cargas.append(el.CargaAplicada(valor=carga, descricao="revestimento"))
    for q in ter.lajes + ter.vigas:
        nome = "contorno" if hasattr(q, "contorno") else "pontos"
        setattr(q, nome, [(fim if x == 9.0 else x, y) for x, y in getattr(q, nome)])
    for p in ed.pilares:
        if p.x == 9.0:
            p.x = fim
    l2.espessura, l2.rebaixo = 0.10, rebaixo
    proj.criterios.append(Criterio("grelha_plastifica_lajes_vigas", 0.0, "edifício", ed.id))
    proj.criterios.append(Criterio("grelha_divisor_torcao_vigas", 1.0, "edifício", ed.id))
    return proj, ed, ter


@pytest.fixture(scope="module")
def desnivel():
    proj, ed, ter = _desiguais(-0.60)
    return lp.processar_pavimento(proj, ed, ter.id).lajes, ter


def test_o_caso_nao_cabe_na_laje_fina(desnivel):
    """O pressuposto: o momento da L1 na viga comum não cabe em 10 cm e cabe em 15 cm."""
    lajes, ter = desnivel
    l1, l2 = (lajes[q.id] for q in ter.lajes)
    ma, mb = l1.momentos.negativo["x1"], l2.momentos.negativo["x0"]
    assert ma > mb
    with pytest.raises(ValueError, match="não cabe na laje de h = 10 cm"):
        dm.dimensionar_continuidade(l1.painel, "x1", ma, l2.painel, "x0", mb, l1.dimensionamento.parametros)


def test_cada_laje_com_a_barra_dela(desnivel):
    lajes, ter = desnivel
    l1, l2 = (lajes[q.id] for q in ter.lajes)
    assert l1.ok and l2.ok, (l1.erro, l2.erro)
    a, b = l1.dimensionamento.camada(dm.NEGATIVA_CONTINUIDADE, "x1"), l2.dimensionamento.camada(dm.NEGATIVA_CONTINUIDADE, "x0")
    assert a.md == pytest.approx(l1.momentos.negativo["x1"]) and b.md == pytest.approx(l2.momentos.negativo["x0"])
    assert a.d > 0.11 and b.d < 0.08 and a.ok and b.ok
    pa, pb = [p for p in l1.armacao.posicoes if p.papel == dm.NEGATIVA_CONTINUIDADE]
    assert (pa.bitola, pa.espacamento) == (a.bitola, a.espacamento) and (pb.bitola, pb.espacamento) == (b.bitola, b.espacamento)
    assert not [p for p in l2.armacao.posicoes if p.papel == dm.NEGATIVA_CONTINUIDADE]      # as duas ficam na L1 (D-1166)


def test_faixas_memoria_e_comparador_nao_misturam_as_lajes(desnivel):
    lajes, ter = desnivel
    l1, l2 = (lajes[q.id] for q in ter.lajes)
    for q, lado, h in ((l1, "x1", 15), (l2, "x0", 10)):
        cam = q.dimensionamento.camada(dm.NEGATIVA_CONTINUIDADE, lado)
        (faixa,) = [r for r in fxs.desenho_da_laje(q, 0.35, lajes) if r.chave == lado]
        assert faixa.lajes == (q.nome,) and faixa.md == pytest.approx(cam.md)
        item = next(i for i in mm.memoria_laje(q, vizinhas=lajes) if i.papel == dm.NEGATIVA_CONTINUIDADE)
        texto = "\n".join(item.linhas)
        assert f"h = {h} cm" in texto and "duas barras" in texto and "D-443" not in texto
    pico = lajes_do_estructo(SimpleNamespace(lajes=lajes))
    for q in (l1, l2):
        assert pico[q.nome]["-", "X"] == max(c.as_necessaria for c in q.dimensionamento.camadas if c.face == dm.SUPERIOR and c.direcao == "x")
    assert pico["L1"]["-", "X"] != pytest.approx(pico["L2"]["-", "X"], rel=0.05)


def test_faixa_editada_avisa_nas_duas_lajes():
    proj, ed, ter = _desiguais(-0.60)
    ter.lajes[1].faixas_editadas = [dict(chave="x0", a0=4.3, a1=5.4, t0=0.1, t1=4.9)]
    r = lp.processar_pavimento(proj, ed, ter.id).lajes[ter.lajes[1].id]
    assert any("x0 sobre a viga de desnível não aplicada" in a for a in r.avisos)


def test_no_mesmo_nivel_a_recusa_e_da_laje_e_a_vizinha_avisa():
    """No mesmo nível a barra passa reta e vale a altura da mais fina (D-443, D-667): a laje é recusada com o motivo; as outras do
    pavimento continuam."""
    proj, ed, ter = _desiguais(0.0)
    lajes = lp.processar_pavimento(proj, ed, ter.id).lajes
    l1, l2 = (lajes[q.id] for q in ter.lajes)
    assert not l1.ok and "x1: continuidade com L2" in l1.erro and "h = 10 cm" in l1.erro
    assert l2.ok and any("sem o negativo (L1 recusada)" in a for a in l2.avisos)


def test_vizinha_avisa_quando_a_barra_dela_ficou_na_recusada():
    """No desnível, com a L1 recusada pelo próprio momento, a barra da L2 (guardada na L1) não é desenhada: a L2 avisa."""
    proj, ed, ter = _desiguais(-0.60)
    original = dm.dimensionar_no_desnivel

    def so_a_l2(p, lado, md, par):
        return original(p, lado, 500.0 if p.h > 0.12 else md, par)
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(dm, "dimensionar_no_desnivel", so_a_l2)
        lajes = lp.processar_pavimento(proj, ed, ter.id).lajes
    l1, l2 = (lajes[q.id] for q in ter.lajes)
    assert "500.00 kN·m/m não cabe na laje de h = 15 cm" in l1.erro
    assert l2.ok and any("sem o negativo (L1 recusada)" in a for a in l2.avisos)
