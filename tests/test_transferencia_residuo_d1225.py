"""D-1225 (VI.10b, obra real): o resíduo de um nó só de laje (sem viga nem pilar) só bloqueia a transferência acima da
precisão relativa que o próprio solver aceita (`nucleo.RESIDUO_RELATIVO`, 1e-6 da carga); antes, 1e-9 travava o pórtico
de uma obra com barras de laje de 6 mm junto à face de viga (1,9e-7 kN no PP). Caso: o modelo da S.3b (laje 4,00 × 2,50
nas vigas 20 × 50); o resultado da grelha ganha, à mão, uma força vertical δ na ponta de uma barra de laje num nó
interno da malha: δ = 1e-7 da carga da laje é ruído e passa; δ = 1e-4 continua erro S3-RESIDUO."""
import dataclasses

import pytest

from estructo.analitico import grelha, transferencia as tr
from test_transferencia_s3b import _modelo

pytestmark = pytest.mark.usefixtures("area_de_carga_nos_eixos")


def _com_residuo(monkeypatch, g, fracao):
    original = grelha.resolvido
    lajes = [b for b in g.barras if b.tipo == "grelha_laje"]
    grau = {}
    for b in lajes:
        for n in (b.no_i, b.no_j):
            grau[n] = grau.get(n, 0) + 1
    so_laje = {n for n, k in grau.items() if k == 4} - {n for b in g.barras if b.tipo != "grelha_laje"
                                                         for n in (b.no_i, b.no_j)}
    alvo = next(b for b in lajes if b.no_i in so_laje)

    def resolvido(snap, caso, **kw):
        r = original(snap, caso, **kw)
        if caso != "PP":
            return r
        total = 25.0 * 0.12 * 3.80 * 2.30
        e = list(r.esforcos[alvo.id])
        e[2] += fracao * total                         # força local z na ponta i (a laje é horizontal: z global)
        esforcos = dict(r.esforcos)
        esforcos[alvo.id] = tuple(e)
        return dataclasses.replace(r, esforcos=esforcos)
    monkeypatch.setattr(grelha, "resolvido", resolvido)


def test_residuo_de_ruido_nao_bloqueia(monkeypatch):
    _proj, _ed, _cob, g, p = _modelo()
    _com_residuo(monkeypatch, g, 1e-7)
    assert [d.codigo for d in tr.transferir(p, [g]).diagnosticos] == []


def test_residuo_de_carga_perdida_bloqueia(monkeypatch):
    _proj, _ed, _cob, g, p = _modelo()
    _com_residuo(monkeypatch, g, 1e-4)
    assert "S3-RESIDUO" in {d.codigo for d in tr.transferir(p, [g]).diagnosticos}
