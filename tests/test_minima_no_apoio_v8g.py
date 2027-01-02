"""V.8g (D-4555): a troca do negativo longo por barra mais fina (D-1735) não deixa nenhuma face de apoio sem a As de cima dele.

Conta à mão (NBR 6118:2023, 17.3.5.2.1, 9.4.2.4 e 9.4.2.5), C30, CA-50, seção retangular: As,mín = 0,15 %·b·h; 20/60: 1,80 cm²; 15/80: 1,80;
30/80: 3,60. Cada barra conta por dist/ℓb até a ponta reta, nada antes de 0,3·ℓb; ℓb de cima em má aderência (h > 60 cm ou barra a mais
de 30 cm da face de baixo): fbd = 2,25·0,7·0,7·0,3·30^(2/3)/1,4 = 2,281 MPa; ø16: 4·434,8/2,281 = 762 mm.
Antes: 1,57 de 1,80; 1,01 de 1,80; 2,01 de 3,60 e, no apoio extremo em que manda o cálculo, 7,80 de 7,95 cm²."""
from __future__ import annotations

import math

import pytest

from estructo.aplicacoes import vigas_do_modelo as vm
from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.vigas import armacao as am

from test_grelha_pavimento import _pilar


def _lb(phi: float) -> float:
    """m; má aderência, C30."""
    return phi / 4000 * (500 / 1.15) / (2.25 * 0.7 * 0.7 * 0.3 * 30 ** (2 / 3) / 1.4)


def _area(barras, x: float) -> float:
    """cm² ancorados em x pelas principais de cima; a ponta com gancho conta inteira."""
    soma = 0.0
    for b in barras:
        if b.face != am.SUPERIOR or b.papel != am.PRINCIPAL or not b.s0 <= x <= b.s1:
            continue
        reto = min([dist / _lb(b.phi) for dist, gancho in ((x - b.s0, b.gancho_e), (b.s1 - x, b.gancho_d)) if not gancho] + [1.0])
        soma += b.qtd * math.pi * b.phi ** 2 / 400 * (reto if reto >= 0.3 else 0.0)
    return soma


def _armada(pontos, larguras, b, alturas, q):
    """(dimensionamento, armação) da viga contínua pelo caminho do programa. `larguras`: dos pilares, na ordem; ponto negativo: balanço."""
    ed = Edificio("x", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Térreo", 3.0, 3.0, "Tipo")])
    fund, ter = ed.pavimentos
    for i, (x, largura) in enumerate(zip([x for x in pontos if x >= 0.0], larguras, strict=True), 1):
        _pilar(ed, f"P{i}", x, 0.0, fund, fund, b=largura)
    v = el.Viga("V1", b=b, h=alturas[0], pontos=[(x, 0.0) for x in pontos],
                secoes_trecho=[{"trecho": i, "b": b, "h": h} for i, h in enumerate(alturas)] if len(alturas) > 1 else [])
    v.cargas.append(el.CargaAplicada(valor=q, descricao="p"))
    ter.vigas.append(v)
    saida, original = [], am.armar_viga

    def guarda(res, *a, **k):
        saida.append((res, original(res, *a, **k)))
        return saida[-1][1]
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(am, "armar_viga", guarda)
        vm.documentos(Projeto(edificios=[ed]), ed, pavimentos=[ter.id], servico=False)
    return saida[-1]


MINIMA = [((-1.5, 0.0, 2.0, 5.0, 11.0, 16.0), (0.2,) * 5, 0.20, 0.6, 40.0, 1.80),
          ((0.0, 2.0, 4.0, 6.0, 12.0), (0.8, 0.5, 0.2, 0.2, 0.8), 0.15, 0.8, 40.0, 1.80),
          ((0.0, 3.0, 5.0, 12.5), (0.2, 0.5, 0.8, 0.5), 0.30, 0.8, 40.0, 3.60)]


@pytest.mark.parametrize("pontos, larguras, b, h, q, as_min", MINIMA)
def test_as_duas_faces_do_p2_somam_a_minima(pontos, larguras, b, h, q, as_min):
    assert as_min == pytest.approx(0.0015 * b * h * 1e4)
    res, arm = _armada(pontos, larguras, b, (h,), q)
    (p2,) = [a for a in res.entrada.apoios if a.nome == "P2"]
    for face in (p2.s0, p2.s1):
        assert _area(arm.barras, face) >= as_min
    assert am.falta_no_apoio(arm.barras, res) == ()


def test_face_do_apoio_extremo_em_que_manda_o_calculo():
    """P1 de 50 cm, 15/60 com Md = 147,4 kN·m na face: a grossa parava a 63 cm dela (0,63/0,762 da ø16) e a fina não completava. A As pedida é a do
    programa; só a que existe na face é contada à mão."""
    res, arm = _armada((0.0, 6.0, 9.0, 11.0), (0.5, 0.3, 0.2, 0.5), 0.15, (0.6, 0.8, 0.8), 60.0)
    (sf,) = [f for f in res.flexao_faces if f.rotulo == "Apoio P1 (dir.)"]
    p1 = res.entrada.apoios[0]
    assert sf.md == pytest.approx(-147.4, abs=0.2)
    assert 2 * 2.011 * (1 + 0.63 / _lb(16.0)) < sf.resultado.as_adotada - 0.5               # sem a fina
    assert _area(arm.barras, p1.s1) >= sf.resultado.as_adotada
    assert am.falta_no_apoio(arm.barras, res) == ()


@pytest.mark.parametrize("agora, perdeu", [
    ({}, False), ({"Apoio P1 (dir.)": 0.50}, False), ({"Apoio P1 (dir.)": 0.30}, False),
    ({"Apoio P1 (dir.)": 0.51}, True), ({"Apoio P2 (esq.)": 0.05}, True)])
def test_a_falta_que_ja_havia_nao_pode_crescer(agora, perdeu):
    assert am._perdeu_as({"Apoio P1 (dir.)": 0.50}, agora) is perdeu
