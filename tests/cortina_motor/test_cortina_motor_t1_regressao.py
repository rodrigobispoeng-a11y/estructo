"""Item 8.31: regressão do caso T1-A da especificação `docs/MELHORIAS_CORTINAS.md`, fixada ANTES dos
itens P1–P7 (8.32 a 8.38), como a própria especificação manda ("Testes primeiro").

Entrada: o projeto do engenheiro, `tests/dados/t1_melhorias_cortina.json` (2026-10-27 21:15Z), sem
alteração — T1 CORTINA ESPACADA, hélice contínua CAA II, H 6,20, D 0,60, s informado 0,75 → s real
10/14 = 0,7143 no alinhamento de 10 m; γ 21, φ' 38°, c' 50 kPa, q 5 kPa; passivo Coulomb δ = φ'/3
(parcela coesiva com Kp de Rankine); coesão no ativo; Fp 1,5; método completo; sobreescavação
10 % ≤ 0,50 (ΔH = 0,50); Weißenbach limitado a s; 12 Ø20, espiral Ø10 c/12,5, c 45 mm.

Oráculo independente: tabela "Caso T1 — dados comuns", linha T1-A ("Atual: fenda d'água até
z_c = 9,53 m"), da verificação à mão do engenheiro na especificação — ficha 5,06 m (Fp 1,5) e
4,00 m (Fp 1,0); Mk 532 kN·m/estaca em z = 8,50 (Fp 1,5) e 469 em z = 7,91 (Fp 1,0); coeficientes
Ka = 0,2379, z_c = 9,53 m. Tolerância da especificação: ±2 % em ficha e M (z com os 2 decimais
impressos). Os valores do app no registro do 8.31 (5,064 / 4,009 m; 531,9 / 468,9 kN·m) ficam
abaixo de 0,3 %.

Os critérios do arquivo são os do 8.29 explicitamente gravados; as chaves criadas depois
(`z_fenda_max` do 8.32, `origem_Mk_Vk` do 8.34) não estão no arquivo e, desde o 8.35a (D-151), ele
abre com os padrões ATUAIS ('ate_H', 'B'). O comportamento "atual" do T1-A é fixado aqui
explicitamente: `z_fenda_max` 'ate_zc' (P1) e `origem_Mk_Vk` 'A' (P4: Mk = máx(equilíbrio com Fp;
passivo pleno), a origem dos Mk da tabela).
"""
import copy
import json
import math
from pathlib import Path

import pytest

from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor.cortina import verificacao as V

ARQ = Path(__file__).parent / 'dados' / 't1_melhorias_cortina.json'


def _projeto(**crit):
    raw = json.loads(ARQ.read_text(encoding='utf-8'))
    p = copy.deepcopy(raw)
    # itens 8.32/8.34 (P1, P4; D-144, D-146): o T1-A é o comportamento "atual" — fenda d'água até z_c
    # e Mk pela origem 'A' — fixado aqui explicitamente (o arquivo, sem as chaves, recebe os padrões
    # atuais 'ate_H' e 'B' desde o 8.35a, D-151). A MEFP gravada no arquivo (False) é mantida.
    p['segments'][0]['criteria']['cortina'].update(
        dict(dict(z_fenda_max='ate_zc', origem_Mk_Vk='A'), **crit))
    return P.validate(p)


@pytest.fixture(scope='module')
def base_fp15():
    return V.calcular_base(_projeto(), 0)


@pytest.fixture(scope='module')
def base_fp10():
    return V.calcular_base(_projeto(Fp=1.0), 0)


def test_coeficientes_e_espacamento_real():
    # Ka = tg²(45° − 38°/2) = 0,2379; z_c = (2c'/√Ka − q)/γ = (2·50/0,48773 − 5)/21 = 9,525 m (√Ka = tg 26° = 0,48773)
    Ka = math.tan(math.radians(45 - 38 / 2)) ** 2
    assert Ka == pytest.approx(.2379, abs=5e-5)
    assert (2 * 50 / math.sqrt(Ka) - 5) / 21 == pytest.approx(9.53, abs=5e-3)
    b = V.calcular_base(_projeto(), 0)
    assert b['s'] == pytest.approx(10 / 14, rel=1e-9)
    # dados comuns travados no próprio teste: ΔH = 10 %·6,20 limitado a 0,50
    assert b['ficha'].adotada.delta_H == pytest.approx(.50, abs=1e-12)


@pytest.mark.parametrize('nome, ficha, Mk, z', [
    ('fp15', 5.06, 532., 8.50),
    ('fp10', 4.00, 469., 7.91),
])
def test_t1a_ficha_e_momento(nome, ficha, Mk, z, base_fp15, base_fp10):
    b = base_fp15 if nome == 'fp15' else base_fp10
    assert b['ficha'].adotada.D_adotada == pytest.approx(ficha, rel=.02)
    assert b['esforcos'].Mk == pytest.approx(Mk, rel=.02)
    assert b['esforcos'].z_Mmax == pytest.approx(z, abs=.01)


def test_t1a_registro_do_app_no_8_31(base_fp15, base_fp10):
    """Regressão estrita (valores do app no 8.31, não oráculo): qualquer mudança dos itens 8.32 a
    8.38 que altere o T1-A com estes critérios tem de aparecer aqui."""
    assert base_fp15['ficha'].adotada.D_adotada == pytest.approx(5.064, abs=1e-3)
    assert base_fp15['esforcos'].Mk == pytest.approx(531.9, abs=.1)
    assert base_fp10['ficha'].adotada.D_adotada == pytest.approx(4.009, abs=1e-3)
    assert base_fp10['esforcos'].Mk == pytest.approx(468.9, abs=.1)
