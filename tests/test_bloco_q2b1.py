"""Q.2b1 (ADR-0010, contrato do Q.2a, D-216): bloco sobre estacas como elemento do modelo.

Caso à mão: Fundação na cota 0 (altura 3,00), Tipo na cota 3,00. Pilar P1 20 × 50 (b = 0,20 em x, h = 0,50 em y,
ângulo 0, inserção no centro) em (5,00; 2,00), nasce na Fundação. Bloco B1 de duas estacas Ø 40 cm:
- origem (5,00; 2,00), ângulo 90°, contorno local u ∈ [−0,85; 0,85], v ∈ [−0,35; 0,35] (1,70 × 0,70), h = 0,70, topo
  10 cm abaixo da Fundação (desnível 0,10), embutimento 5 cm; estacas E1 (−0,60; 0) e E2 (0,60; 0) (3 Ø entre eixos),
  E2 com comprimento 12 m.
- Local → planta com θ = 90°: (u, v) → (5 − v; 2 + u). Cantos: (−0,85; −0,35) → (5,35; 1,15); (0,85; −0,35) →
  (5,35; 2,85); (0,85; 0,35) → (4,65; 2,85); (−0,85; 0,35) → (4,65; 1,15). Estacas: E1 → (5,00; 1,40), E2 → (5,00; 2,60).
- Pilar no bloco: planta x ∈ [4,90; 5,10], y ∈ [1,75; 2,25]; planta → local (rotação de −90°): (dx, dy) → (dy; −dx),
  então u ∈ [−0,25; 0,25], v ∈ [−0,10; 0,10]: centroide (0; 0), área 0,10 m².
- Contrato: fck = o das fundações do edifício (30 MPa), fyk = 500 MPa (CA-50), cobrimento CAA II em contato com o
  solo = 30 mm (NBR 6118, tabela 7.2, valor do módulo `normas.durabilidade_6118`). Peso próprio do contrato:
  25 × 1,70 × 0,70 × 0,70 = 20,825 kN no centroide local (0; 0).
- 3D: topo em 0 − 0,10 = −0,10, fundo em −0,80; cabeças em −0,80 + 0,05 = −0,75; E2 até −12,75; E1 sem comprimento,
  toco de 1 m só para a vista (até −1,75).
- Espelhar pela reta y = 2 (θ = 0): a origem fica; o ângulo vira 2·0 − 90° = 270°; o local espelha em v. Estaca
  assimétrica E1 em (−0,60; 0,10), β = 30°: planta (5 − 0,10; 2 − 0,60) = (4,90; 1,40) → espelhada (4,90; 2,60).
  Depois do comando, local (−0,60; −0,10) com θ = 270°: (u, v) → (5 + v; 2 − u) = (4,90; 2,60). Direção em planta da
  estaca inclinada: θ + β = 120° antes; espelhada pelo eixo x, −120° = 240°; depois do comando 270° + (−30°) = 240°.
- Girar 90° em volta de (5; 2): E1 (5,00; 1,40) → (5,60; 2,00); o ângulo vira 180° e E1 local fica (−0,60; 0):
  (5 − (−0,60); 2) = (5,60; 2,00).
"""
import math

import pytest

from estructo.fundacoes.blocos import contrato as ct
from estructo.geometria import poligonos as pg
from estructo.geometria import solidos
from estructo.modelo import AVISO, ERRO, Edificio, Pavimento, Projeto, validar
from estructo.modelo import arquivo
from estructo.modelo import blocos as bl
from estructo.modelo import comandos as cmd
from estructo.modelo import elementos as el

CONTORNO = [(-0.85, -0.35), (0.85, -0.35), (0.85, 0.35), (-0.85, 0.35)]


def _caso():
    ed = Edificio("Blocos", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                       Pavimento("Tipo", 3.0, 3.0, "Tipo")])
    proj = Projeto(edificios=[ed])
    fund, tipo = ed.pavimentos
    p1 = el.Pilar("P1", id="P1", x=5.0, y=2.0, nasce_pavimento_id=fund.id, morre_pavimento_id=tipo.id,
                  nasce_em="Pilar, sapata, bloco, tubulão ou cortina")
    el.sincronizar_lances(ed, p1)
    for lc in p1.lances:
        lc.b, lc.h = 0.20, 0.50
    ed.pilares.append(p1)
    b1 = el.BlocoEstacas("B1", id="B1", origem=(5.0, 2.0), angulo=math.pi / 2, contorno=list(CONTORNO), altura=0.70,
                         desnivel_topo=0.10, embutimento=0.05,
                         estacas=[ct.Estaca("E1", -0.60, 0.0, 0.40), ct.Estaca("E2", 0.60, 0.0, 0.40, comprimento=12.0)],
                         pilares=["P1"])
    fund.blocos.append(b1)
    return proj, ed, fund, b1


def _problemas(proj, sev=ERRO):
    return [p for p in validar(proj) if p.severidade == sev and "blocos" in p.caminho]


def _arred(pts):
    return sorted((round(x, 9) + 0.0, round(y, 9) + 0.0) for x, y in pts)


def test_geometria_na_planta():
    *_r, b1 = _caso()
    assert _arred(bl.contorno_na_planta(b1)) == [(4.65, 1.15), (4.65, 2.85), (5.35, 1.15), (5.35, 2.85)]
    assert {e.id: tuple(round(c, 9) + 0.0 for c in xy) for e, xy in bl.estacas_na_planta(b1)} == {
        "E1": (5.0, 1.4), "E2": (5.0, 2.6)}
    assert bl.para_local(b1, bl.para_planta(b1, (0.3, -0.2))) == pytest.approx((0.3, -0.2))


def test_conversao_para_o_contrato():
    proj, ed, fund, b1 = _caso()
    c = bl.para_contrato(ed, fund.id, b1)
    assert isinstance(c, ct.Bloco) and c.id == "B1"
    assert c.estacas[0] is b1.estacas[0]                 # a mesma estaca do contrato, sem cópia de campos
    assert c.contorno == tuple(CONTORNO) and c.altura == 0.70 and c.embutimento == 0.05
    assert (c.fck, c.fyk, c.cobrimento) == pytest.approx((30.0, 500.0, 0.030))
    (p1,) = c.pilares
    assert (p1.id, p1.x, p1.y, p1.rotacao) == ("P1", pytest.approx(0.0, abs=1e-12), pytest.approx(0.0, abs=1e-12), 0.0)
    assert pg.area(p1.poligono) == pytest.approx(0.10, rel=1e-12)
    assert _arred(p1.contorno()) == [(-0.25, -0.1), (-0.25, 0.1), (0.25, -0.1), (0.25, 0.1)]
    assert ct.peso_proprio(c) == pytest.approx((20.825, 0.0, 0.0), abs=1e-12)
    # valores do bloco vencem os do edifício
    b1.fck, b1.fyk, b1.cobrimento = 35.0, 600.0, 0.05
    c = bl.para_contrato(ed, fund.id, b1)
    assert (c.fck, c.fyk, c.cobrimento) == (35.0, 600.0, 0.05)
    # cobrimento do usuário no edifício (mm) para "em contato com o solo"
    b1.cobrimento = None
    ed.cobrimentos_usuario = {"em contato com o solo": 45.0}
    assert bl.para_contrato(ed, fund.id, b1).cobrimento == pytest.approx(0.045)


def test_solidos_3d():
    proj, ed, fund, b1 = _caso()
    prismas = {p.id.split(":")[-1] if p.tipo == "Estaca" else "bloco": p for p in solidos.solidos_do_elemento(ed, "B1")}
    assert set(prismas) == {"bloco", "E1", "E2"}
    bloco = prismas["bloco"]
    assert (bloco.tipo, bloco.z0, bloco.z1) == ("Bloco", pytest.approx(-0.80), pytest.approx(-0.10))
    assert pg.area(bloco.contorno) == pytest.approx(1.70 * 0.70)
    assert (prismas["E1"].z0, prismas["E1"].z1) == (pytest.approx(-1.75), pytest.approx(-0.75))
    assert (prismas["E2"].z0, prismas["E2"].z1) == (pytest.approx(-12.75), pytest.approx(-0.75))
    assert pg.area(prismas["E2"].contorno) == pytest.approx(math.pi * 0.2 ** 2, rel=1e-9)   # mesma área (D-81)
    assert pg.centroide(prismas["E2"].contorno) == pytest.approx((5.0, 2.6))
    assert "B1" in solidos.solidos_do_edificio(ed)


def test_modelo_valido_e_arquivo(tmp_path):
    proj, ed, fund, b1 = _caso()
    assert not _problemas(proj) and not _problemas(proj, AVISO)
    lido = arquivo.abrir(arquivo.salvar(proj, tmp_path / "b.estr"))
    (b,) = lido.edificios[0].pavimentos[0].blocos
    assert b == b1 and isinstance(b.estacas[0], ct.Estaca) and isinstance(b.origem, tuple)
    assert isinstance(b.contorno[0], tuple)


@pytest.mark.parametrize("mudar, trecho, sev", [
    (lambda b, ed: setattr(b, "estacas", []), "bloco sem estacas", ERRO),
    (lambda b, ed: setattr(b, "embutimento", 0.70), "embutimento", ERRO),
    (lambda b, ed: setattr(b, "altura", 0.0), "altura", ERRO),
    (lambda b, ed: setattr(b, "contorno", [(0.0, 0.0), (1.0, 0.0)]), "contorno", ERRO),
    (lambda b, ed: b.estacas.append(ct.Estaca("E3", 1.20, 0.0, 0.40)), "fora do bloco", ERRO),
    (lambda b, ed: b.estacas.append(ct.Estaca("E1", 0.0, 0.0, 0.40)), "mesmo nome", ERRO),
    (lambda b, ed: b.estacas.append(ct.Estaca("E3", 0.0, 0.0, 0.0)), "diâmetro", ERRO),
    (lambda b, ed: b.estacas.append(ct.Estaca("E3", 0.0, 0.0, 0.40, inclinacao=90.0)), "inclinação", ERRO),
    (lambda b, ed: b.estacas.append(ct.Estaca("E3", 0.0, 0.0, 0.40, adm_compressao=-1.0)), "adm compressao", ERRO),
    # a 0,15 m da borda (0,85 − 0,70) com raio 0,20: a estaca sai do contorno
    (lambda b, ed: setattr(b, "estacas", [ct.Estaca("E1", 0.70, 0.0, 0.40)]), "sai do contorno", AVISO),
    (lambda b, ed: setattr(b, "pilares", ["P9"]), "pilar inexistente", ERRO),
    (lambda b, ed: setattr(b, "pilares", ["P1", "P1"]), "pilar repetido", ERRO),
    (lambda b, ed: setattr(ed.pilares[0], "nasce_pavimento_id", ed.pavimentos[1].id), "não nasce", ERRO),
    # bloco levado para y ∈ [2,15; 3,85]: o P1 (y de 1,75 a 2,25) sai do bloco
    (lambda b, ed: setattr(b, "origem", (5.0, 3.0)), "sai do bloco", AVISO),
    (lambda b, ed: setattr(b, "fck", 0.0), "fck", ERRO),
])
def test_validacao(mudar, trecho, sev):
    proj, ed, _fund, b1 = _caso()
    mudar(b1, ed)
    assert any(trecho in p.mensagem for p in _problemas(proj, sev)), [p.mensagem for p in validar(proj)]


def test_nome_repetido_e_pilar_em_dois_blocos():
    proj, ed, fund, b1 = _caso()
    fund.blocos.append(el.BlocoEstacas("B1", origem=(9.0, 2.0), contorno=list(CONTORNO), pilares=["P1"],
                                       estacas=[ct.Estaca("E1", 0.0, 0.0, 0.40)]))
    msgs = [p.mensagem for p in _problemas(proj)]
    assert any("nome de bloco repetido" in m for m in msgs) and any("outra fundação" in m for m in msgs)   # P.6i1: blocos e sapatas


def test_comandos_criar_mover_apagar_e_pilar_apagado():
    proj, ed, fund, b1 = _caso()
    fund.blocos.clear()
    dif = cmd.criar(ed, b1, fund.id)
    cmd.aplicar(ed, dif)
    assert fund.blocos == [b1] and cmd.localizar(ed, "B1")[0] == "BlocoEstacas"
    dif = cmd.mover(ed, ["B1"], 1.0, -0.5)
    cmd.aplicar(ed, dif)
    assert b1.origem == pytest.approx((6.0, 1.5))
    cmd.reverter(ed, dif)
    assert b1.origem == pytest.approx((5.0, 2.0))
    with pytest.raises(cmd.ComandoRecusado):              # o bloco depende do pilar
        cmd.apagar(ed, ["P1"])
    dif = cmd.apagar(ed, ["P1"], propagar=True)
    cmd.aplicar(ed, dif)
    assert b1.pilares == [] and not ed.pilares
    cmd.reverter(ed, dif)
    assert b1.pilares == ["P1"]
    dif = cmd.apagar(ed, ["B1"])
    cmd.aplicar(ed, dif)
    assert fund.blocos == []


def test_espelhar_e_girar():
    proj, ed, fund, b1 = _caso()
    b1.estacas[0] = ct.Estaca("E1", -0.60, 0.10, 0.40, inclinacao=10.0, azimute=30.0)
    assert dict((e.id, xy) for e, xy in bl.estacas_na_planta(b1))["E1"] == pytest.approx((4.9, 1.4))
    cmd.aplicar(ed, cmd.espelhar(ed, ["B1"], (0.0, 2.0), (10.0, 2.0), apagar_originais=True))
    b = fund.blocos[0]
    assert b.angulo == pytest.approx(3 * math.pi / 2)
    e1 = next(e for e in b.estacas if e.id == "E1")
    assert (e1.x, e1.y) == pytest.approx((-0.60, -0.10))
    assert dict((e.id, xy) for e, xy in bl.estacas_na_planta(b))["E1"] == pytest.approx((4.9, 2.6))
    assert (math.degrees(b.angulo) + e1.azimute) % 360 == pytest.approx(240.0)
    assert pg.area_assinada(b.contorno) > 0                    # continua anti-horário
    # girar 90° em volta de (5; 2), a partir do caso original
    proj, ed, fund, b1 = _caso()
    cmd.aplicar(ed, cmd.girar(ed, ["B1"], (5.0, 2.0), math.pi / 2))
    assert fund.blocos[0].angulo == pytest.approx(math.pi)
    assert dict((e.id, xy) for e, xy in bl.estacas_na_planta(fund.blocos[0]))["E1"] == pytest.approx((5.6, 2.0))


@pytest.mark.parametrize("ids", [["B1"], ["B1", "P1"]])
def test_copiar_leva_so_os_pilares_copiados_junto(ids):
    """Revisão do Q.2b1: a cópia não pode apontar o pilar do original (um pilar nasce num bloco só)."""
    proj, ed, fund, b1 = _caso()
    dif = cmd.copiar(ed, ids, 5.0, 0.0)
    cmd.aplicar(ed, dif)
    copia = next(b for b in fund.blocos if b.id != "B1")
    if "P1" in ids:
        p_copia = next(p for p in ed.pilares if p.id != "P1")
        assert copia.pilares == [p_copia.id]
    else:
        assert copia.pilares == []
    assert b1.pilares == ["P1"]
    assert not _problemas(proj) and not _problemas(proj, AVISO)


def test_espelhar_copiando_nao_liga_o_pilar_do_original():
    proj, ed, fund, b1 = _caso()
    cmd.aplicar(ed, cmd.espelhar(ed, ["B1"], (10.0, 0.0), (10.0, 5.0)))
    copia = next(b for b in fund.blocos if b.id != "B1")
    assert copia.pilares == [] and not _problemas(proj)
