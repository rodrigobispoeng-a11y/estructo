"""U.15r2 (M.8b, 28/11/2026): envoltórias de momento fletor e de força cortante (ELU) da viga desenhadas no memorial,
a partir dos diagramas que o processamento guardou (`VigaProcessada.esforco`), sem cálculo novo. Momento positivo
desenhado abaixo do eixo (lado tracionado, como no TQS).

Conferência à mão, caso A do `test_memorial_m3_vigas` (V1 20 × 50, L = 5,00 m, 20 kN/m, molas dos pilares,
combinação ELU com γ = 1,4; M_MEIO e M_APOIO de `test_fatia_viga_grelha` são para 10 kN/m):
- máximo positivo = 1,4·2·M_MEIO, em tf·m, no meio do vão;
- mínimo negativo = −1,4·2·M_APOIO, nos apoios;
- cortante máxima = 1,4·20·5,00/2 = 70 kN = 7,14 tf no apoio da esquerda.
"""
from __future__ import annotations

import pytest
from test_fatia_viga_grelha import M_APOIO, M_MEIO, caso

from estructo import memoria as me
from estructo.vigas import memoria_viga as mv
from estructo.vigas import processamento as pr

KN_TF = 9.80665


def _br(v):
    return f"{v:.2f}".replace(".", ",")


@pytest.fixture(scope="module")
def memoria():
    proj, ed, ter, v = caso(q=20.0)
    proc = pr.processar_pavimento(proj, ed, ter.id)
    return mv.memoria_da_viga(proc.vigas[v.id], ter.id, ter.nome)


def _figuras(m):
    return [b for b in m.secoes[0].blocos if isinstance(b, me.Figura)]


def test_envoltorias_de_momento_e_cortante(memoria):
    fm, fv = _figuras(memoria)
    assert fm.legenda.startswith("Envoltória de momentos fletores (ELU)")
    assert fv.legenda.startswith("Envoltória de forças cortantes (ELU)")
    textos_m = {t[2] for t in fm.textos}
    assert _br(1.4 * 2 * M_MEIO / KN_TF) in textos_m                  # positivo no vão
    assert _br(-1.4 * 2 * M_APOIO / KN_TF) in textos_m                # negativo no apoio
    textos_v = {t[2] for t in fv.textos}
    assert _br(1.4 * 20 * 5.0 / 2 / KN_TF) in textos_v                # 7,14 tf
    # eixo da viga de 0 a 5,00 m; momento positivo desenhado abaixo do eixo
    xs = [c for ln in fm.linhas for c in (ln[0], ln[2])]
    assert min(xs) == pytest.approx(0.0) and max(xs) == pytest.approx(5.0)
    meio = min((ln for ln in fm.linhas if ln[1] != 0.0 or ln[3] != 0.0), key=lambda ln: abs(ln[0] - 2.5))
    assert meio[1] < 0.0


def test_secoes_da_viga_nao_mudam(memoria):
    """As figuras entram na seção de dados: os números dos passos (síntese e pendências) ficam os mesmos."""
    assert [s.titulo for s in memoria.secoes][:2] == ["Dados da viga", "Vão 1: flexão (17.2.2 e 17.3.5.2)"]
