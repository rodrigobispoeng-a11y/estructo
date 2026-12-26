"""Q.5h5 — linha do CSFM 3D no quadro de armaduras (`comparacao.armadura_csfm_3d`). A carga última do 3D leva
minutos: aqui ela é trocada por uma função conhecida (pu = k·As, os pilares e as As passados a ela conferidos), e o
teste confere a busca, a razão x/y da referência, o tirante por lado no bloco de 3 estacas, as notas e os avisos de
andamento. O 3D em si tem os oráculos de test_blocos_csfm_3d.py."""
from __future__ import annotations

import math
from dataclasses import dataclass

import pytest

from estructo.fundacoes.blocos import comparacao as cmp
from estructo.fundacoes.blocos import csfm_bloco as cb
from estructo.fundacoes.blocos.contrato import Bloco, Carregamento, Esforcos, Estaca, PilarNoBloco, retangulo


@dataclass
class _Pu:
    Pu: float


def _bloco4(pilares=None):
    a = 0.6
    est = tuple(Estaca(f"E{i}", x, y, 0.4) for i, (x, y) in enumerate(((-a, -a), (a, -a), (a, a), (-a, a)), 1))
    pil = pilares or (PilarNoBloco("P1", 0.0, 0.0, retangulo(0.4, 0.4)),)
    return Bloco("B4", ((-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0)), 0.8, est, pil, fck=25.0,
                 cobrimento=0.05)


def test_malha_h_sobre_8_entre_5_e_10_cm():
    assert cmp.malha_csfm_3d(_bloco4()) == pytest.approx(0.10)
    from dataclasses import replace
    assert cmp.malha_csfm_3d(replace(_bloco4(), altura=0.6)) == pytest.approx(0.075)
    assert cmp.malha_csfm_3d(replace(_bloco4(), altura=0.3)) == pytest.approx(0.05)


def test_quatro_estacas_dois_pilares_com_a_razao_da_referencia(monkeypatch):
    """Dois pilares de 600 e 400 kN (Nd = 1 000 kN); referência B3 com 12 e 8 cm² (razão 1,5). Carga última
    conhecida: pu = 100 kN por cm² de As,x (As,y = As,x/1,5 conferida em cada chamada) → As,x = 10 cm² (a 5 %),
    As,y = As,x/1,5; λu com a As do B3 (12 cm²) = 1 200/1 000 = 1,20."""
    chamadas = []

    def falso(bloco, ax, ay, dl, h, **kw):
        chamadas.append((ax, ay, h, kw))
        assert ay == pytest.approx(ax / 1.5)
        assert set(kw["esforcos"]) == {"P1", "P2"} and "as_lado" not in kw
        return _Pu(100.0 * 1e4 * ax)
    monkeypatch.setattr(cb, "carga_ultima_3d", falso)
    b = _bloco4((PilarNoBloco("P1", -0.3, 0.0, retangulo(0.3, 0.3)), PilarNoBloco("P2", 0.3, 0.0, retangulo(0.3, 0.3))))
    carga = Carregamento("C1", {"P1": Esforcos(N=600.0, My=20.0), "P2": Esforcos(N=400.0, Vx=5.0)},
                         com_peso_proprio=False)
    ref = cmp.ArmaduraMetodo("B3 — bielas e tirantes (x)", 12.0, 8.0)
    avisos = []
    r = cmp.armadura_csfm_3d(b, carga, 0.0625, referencias=(ref,), aviso=lambda *a: avisos.append(a))
    assert 10.0 <= r.as_x <= 10.0 * 1.05 and r.as_y == pytest.approx(r.as_x / 1.5)
    assert all(h == pytest.approx(0.10) for _, _, h, _ in chamadas)
    assert len(avisos) == len(chamadas) and avisos[0][0] == 1
    notas = " | ".join(r.notas)
    assert "2 pilares" in notas and "momentos dos pilares" in notas and "cortantes e torção" in notas
    assert "λu com a As do B3 (12,00 cm²) = 1,20" in notas


def test_tres_estacas_tirante_por_lado(monkeypatch):
    """Bloco de 3 estacas (triângulo com um lado em x): o tirante vai sobre os lados (`as_lado`); com pu = 200 kN por
    cm² e Nd = 1 000 kN, As = 5 cm² por lado (a 5 %), e só o lado em x entra na coluna x (como o B1)."""
    def falso(bloco, ax, ay, dl, h, **kw):
        assert ax == 0.0 and ay == 0.0
        assert "esforcos" not in kw                     # um pilar sem momento: deslocamento imposto (caminho validado)
        return _Pu(200.0 * 1e4 * kw["as_lado"])
    monkeypatch.setattr(cb, "carga_ultima_3d", falso)
    e = 1.2
    rr = e / math.sqrt(3)
    pos = ((0.0, rr), (-e / 2, -rr / 2), (e / 2, -rr / 2))
    R = rr + 0.7
    cont = tuple((R * math.cos(math.radians(90 + 120 * k)), R * math.sin(math.radians(90 + 120 * k))) for k in range(3))
    b = Bloco("B3", cont, 0.8, tuple(Estaca(f"E{k}", x, y, 0.4) for k, (x, y) in enumerate(pos, 1)),
              (PilarNoBloco("P1", 0.0, 0.0, retangulo(0.4, 0.4)),), fck=25.0, cobrimento=0.05)
    r = cmp.armadura_csfm_3d(b, Carregamento("C1", {"P1": Esforcos(N=1000.0)}, com_peso_proprio=False), 0.1)
    assert 5.0 <= r.as_x <= 5.25 and r.as_y is None
    assert any("3 lados" in n for n in r.notas)


def test_pilar_tracionado_e_estaca_inclinada_ficam_fora():
    b = _bloco4()
    r = cmp.armadura_csfm_3d(b, Carregamento("C1", {"P1": Esforcos(N=-10.0)}, com_peso_proprio=False))
    assert r.as_x is None and "compressão" in r.motivo
    from dataclasses import replace
    b2 = replace(b, estacas=(replace(b.estacas[0], inclinacao=0.1),) + b.estacas[1:])
    r = cmp.armadura_csfm_3d(b2, Carregamento("C1", {"P1": Esforcos(N=100.0)}, com_peso_proprio=False))
    assert r.as_x is None and "verticais" in r.motivo
