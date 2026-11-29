"""Q.5k3: os casos do roteiro CT-D de blocos (D-247) batem com o estudo e com os arquivos gerados.

Oráculo: o estudo da D-247 (`docs/blocos/ESTUDO-D-247.md`, 2.1), cálculo à mão das reações do pilar 20 × 80 com
Mx = 50 kN·m sobre 4 estacas a ±0,60 m: R = 1000/4 ± 50·0,6/(4·0,6²) = 250 ± 20,83 → E1 = E2 = 270,83 e
E3 = E4 = 229,17 kN (Mx > 0 comprime o lado −y, convenção do contrato); e a recusa da treliça com h = 0,60 m por
mecanismo (resíduo de 61 kN no estudo).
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
    assert set(cs) == {"CT-B1-h60", "CT-B1-h80", "CT-B2-h60", "CT-B2-h80"}
    b, esf = cs["CT-B1-h60"]
    r = ferr._resultado("CT-B1-h60", b, esf)
    assert r["reacoes_kN"]["R2"] == pytest.approx({"E1": 270.83, "E2": 270.83, "E3": 229.17, "E4": 229.17}, abs=0.01)
    assert r["reacoes_kN"]["R1"] == r["reacoes_kN"]["R2"]
    assert r["B3"]["resolveu"] is False and "mecanismo" in r["B3"]["motivo_trelica"]
    assert len(cs["CT-B2-h80"][0].estacas) == 5


def test_arquivos_gerados_estao_em_dia():
    ferr = _ferramenta()
    gravado = json.loads((RAIZ / "docs" / "validacao" / "blocos-d247" / "resultados.json").read_text(encoding="utf-8"))
    atual = [ferr._resultado(cid, b, esf) for cid, _d, b, esf in ferr.casos()]
    assert gravado["resultados"] == json.loads(json.dumps(atual, ensure_ascii=False))
