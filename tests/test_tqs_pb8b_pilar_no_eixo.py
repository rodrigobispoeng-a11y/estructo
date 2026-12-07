"""PB.8b (OBRA-3, P103 que nasce no P2, D-1253): o pilar que nasce em pilar fora do eixo maior do de baixo vai ao TQS com
o centro no eixo (até 5 cm), com aviso; o Estructo não muda e a volta sem mudança no TQS fica vazia.

Cálculo à mão (m): P2 19 × 50 a 0°, centro (0; 0), morre na planta 1: eixo maior (h = 0,50 ao longo de y) é a reta
x = 0. P103 14 × 25 a 90°, centro (−0,03; −0,165), nasce na planta 1 sobre o P2 (dentro dele: |x| ≤ 0,095,
|y| ≤ 0,25). Projeção no eixo: (0; −0,165) → deslocamento (+3,0; 0) cm. A 6 cm do eixo (x = −0,06): passa do limite
de 5 cm e vai onde está."""
import copy

import pytest

from estructo.modelo import Edificio, Pavimento
from estructo.modelo import elementos as el
from estructo.tqs import atualizar_original as ao
from estructo.tqs import ida


def _edificio(x103=-0.03):
    e = Edificio("T", "Residencial", pavimentos=[Pavimento("Fund", 0.0, 3.0, "Fundação"),
                                                Pavimento("Sup", 3.0, 3.0, "Tipo"), Pavimento("Cob", 6.0, 3.0, "Tipo")])
    f, s, c = e.pavimentos
    p2 = el.Pilar("P2", x=0.0, y=0.0, nasce_pavimento_id=f.id, morre_pavimento_id=s.id)
    p103 = el.Pilar("P103", x=x103, y=-0.165, angulo=1.5707963267948966, nasce_pavimento_id=s.id,
                    morre_pavimento_id=c.id, nasce_em=el.APOIOS_PILAR[3])
    for p, (b, h) in ((p2, (0.19, 0.50)), (p103, (0.14, 0.25))):
        el.sincronizar_lances(e, p)
        for lc in p.lances:
            lc.b, lc.h = b, h
        e.pilares.append(p)
    return e


def _p(pac, nome):
    return next(p for p in pac["pilares"] if p["nome"] == nome)


def test_pilar_que_nasce_fora_do_eixo_vai_ao_eixo_do_apoio():
    e = _edificio()
    pac = ida.pacote(e)
    (lc,) = _p(pac, "P103")["lances"]
    assert lc["centro"] == pytest.approx([0.0, -16.5], abs=1e-6)
    assert _p(pac, "P2")["lances"][0]["centro"] == pytest.approx([0.0, 0.0], abs=1e-6)
    assert any("P103: nasce no P2 fora do eixo dele; vai como pilar com o centro no eixo do P2 (3.0 cm" in a
               for a in pac["avisos"])
    assert e.pilares[1].x == -0.03                    # o Estructo não muda


def test_alem_de_5_cm_vai_onde_esta():
    pac = ida.pacote(_edificio(-0.06))
    assert _p(pac, "P103")["lances"][0]["centro"] == pytest.approx([-6.0, -16.5], abs=1e-6)
    assert not any("D-1253" in a for a in pac["avisos"])


def test_volta_sem_mudanca_fica_vazia():
    e = _edificio()
    base = ida.pacote(e)
    assert ao.planejar(e, base, copy.deepcopy(base), e).vazia
