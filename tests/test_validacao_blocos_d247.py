"""Q.5k3: os casos do roteiro CT-D de blocos (D-247) batem com o estudo e com os arquivos gerados.

Oráculo: o estudo da D-247 (`docs/blocos/ESTUDO-D-247.md`, 2.1), cálculo à mão das reações do pilar 20 × 80 com
Mx = 50 kN·m sobre 4 estacas a ±0,60 m: R = 1000/4 ± 50·0,6/(4·0,6²) = 250 ± 20,83 → E1 = E2 = 270,83 e
E3 = E4 = 229,17 kN (Mx > 0 comprime o lado −y, convenção do contrato); e a recusa da treliça com h = 0,60 m por
mecanismo (resíduo de 61 kN no estudo). CT-B3 (Q.5j2, leitura do TQS desde o Q.5j3): 2 estacas, N = 2100 → 1050 kN
cada; Fusco B à mão como em `tests/test_blocos_fusco_tqs.py`, com o ap do quadrado equivalente √(0,5 × 0,3) =
0,3873 m: c = 0,60 − 0,25 × 0,3873 = 0,5032 m; x = 0,22297 m (γn·Nd a 0,20·fcd, 45°); d = 0,80 − 0,062 = 0,738;
z = d − x/2 = 0,62652 m; Rs = 1050 × 0,5032/0,62652 = 843,3 kN; As = 19,40 cm².
"""
import importlib.util
import json
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]


def _ferramenta():
    spec = importlib.util.spec_from_file_location("validacao_blocos_d247", RAIZ / "tools" / "validacao_blocos_d247.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_casos_e_reacoes_do_estudo():
    ferr = _ferramenta()
    cs = {cid: (b, esf) for cid, _d, b, esf in ferr.casos()}
    assert set(cs) == {"CT-B1-h60", "CT-B1-h80", "CT-B2-h60", "CT-B2-h80", "CT-B3-h80"}
    b, esf = cs["CT-B1-h60"]
    r = ferr._resultado("CT-B1-h60", b, esf)
    assert r["reacoes_kN"]["R2"] == pytest.approx({"E1": 270.83, "E2": 270.83, "E3": 229.17, "E4": 229.17}, abs=0.01)
    assert r["reacoes_kN"]["R1"] == r["reacoes_kN"]["R2"]
    assert r["B3"]["resolveu"] is False and "mecanismo" in r["B3"]["motivo_trelica"]
    assert len(cs["CT-B2-h80"][0].estacas) == 5
    b, esf = cs["CT-B3-h80"]
    r = ferr._resultado("CT-B3-h80", b, esf)
    assert r["reacoes_kN"]["R2"] == pytest.approx({"E1": 1050.0, "E2": 1050.0}, abs=0.01)
    import math
    x = (-1.6 + math.sqrt(1.6 ** 2 + 16 * (1.2 * 2100 / (0.2 * 25 / 1.4 * 1000) - 0.15))) / 8
    rs = 1050 * (0.60 - 0.25 * math.sqrt(0.15)) / (0.80 - 0.062 - x / 2)
    assert r["Fusco B"]["As_x_cm2"] == pytest.approx(rs / (50 / 1.15), abs=0.006)
    assert round(r["Fusco B"]["As_x_cm2"], 1) == 19.4


def test_arquivos_gerados_estao_em_dia():
    ferr = _ferramenta()
    gravado = json.loads((RAIZ / "docs" / "validacao" / "blocos-d247" / "resultados.json").read_text(encoding="utf-8"))
    atual = [ferr._resultado(cid, b, esf) for cid, _d, b, esf in ferr.casos()]
    assert gravado["resultados"] == json.loads(json.dumps(atual, ensure_ascii=False))
