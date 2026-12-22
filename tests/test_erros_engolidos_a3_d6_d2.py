"""A3 + D6 + D2 (revisão do código, 10/12/2026): pontos que pulavam um item calados.

- `falhas_esperadas.registrar`: o erro esperado do ponto fica em DEBUG; outro tipo (provável erro de programação) vai
  ao registro como WARNING com o rastro, uma vez por ponto e tipo. O item continua pulado (nada muda no resultado).
- A3 `grelha.resolver_grelha_completa`: caso com mecanismo fica de fora calado (o pórtico refaz); erro de programação
  fica de fora e é registrado. `mola_laje._calcular`: grelha sem apoio → sem mola (o pórtico avisa K2-MOLA-LAJE); erro
  de programação → sem mola e registrado.
- D6 `reserva_dxf`: a entidade do DXF que o ezdxf não copia fica de fora, contada, e a reserva ganha a pendência
  «1 entidade do desenho do TQS não foi lida (1 HATCH)».
- D2 `laje_desenho._recusada`: opção de texto recusada por geometria em DEBUG; outro erro registrado.
"""
from __future__ import annotations

import logging
from types import SimpleNamespace as NS

import ezdxf
import pytest

from estructo import falhas_esperadas as fe


@pytest.fixture(autouse=True)
def _limpo():
    fe.esquecer()
    yield
    fe.esquecer()


def _avisos(caplog):
    return [r for r in caplog.records if r.levelno >= logging.WARNING]


def test_registrar_separa_esperado_de_inesperado(caplog):
    log = logging.getLogger("teste.falhas")
    caplog.set_level(logging.DEBUG, logger="teste.falhas")
    assert fe.registrar(log, "ponto", ValueError("fora")) is False
    assert not _avisos(caplog)
    assert fe.registrar(log, "ponto", AttributeError("sumiu")) is True
    assert fe.registrar(log, "ponto", AttributeError("de novo")) is True      # repetido: não registra outra vez
    av = _avisos(caplog)
    assert len(av) == 1 and "AttributeError" in av[0].getMessage() and av[0].exc_info is not None


def test_grelha_completa_mecanismo_calado_e_erro_de_programacao_registrado(monkeypatch, caplog):
    from estructo.analitico import grelha
    from estructo.analitico.solver.nucleo import Mecanismo
    snap = NS(erros=(), casos=[NS(id="G"), NS(id="Q"), NS(id="V")])
    monkeypatch.setattr(grelha, "carregada", lambda *a, **k: snap)

    def resolvido(s, caso):
        if caso == "G":
            raise Mecanismo("grau de liberdade sem rigidez")
        if caso == "Q":
            raise AttributeError("atributo que sumiu")
        return "ok"
    monkeypatch.setattr(grelha, "resolvido", resolvido)
    caplog.set_level(logging.DEBUG)
    s, res = grelha.resolver_grelha_completa(None, None, "pav", 0, 1)
    assert s is snap and res == {"V": "ok"}
    av = _avisos(caplog)
    assert len(av) == 1 and "caso Q" in av[0].getMessage()


@pytest.mark.parametrize("erro, registra", [("mecanismo", False), ("programacao", True)])
def test_mola_da_laje_sem_mola_e_registro(monkeypatch, caplog, erro, registra):
    from estructo.analitico import mola_laje as ml
    from estructo.analitico.solver.nucleo import Mecanismo
    monkeypatch.setattr(ml, "replace", lambda s, **k: s)
    monkeypatch.setattr(ml.ct, "com_hash", lambda s: s)
    snap = NS(erros=(), casos=(), vinculos=[NS(no="N1", origem=[NS(elemento_id="A1")])])

    def resolver(s, c):
        raise Mecanismo("sem apoio") if erro == "mecanismo" else NameError("nome errado")
    caplog.set_level(logging.DEBUG)
    # RR.15: os três casos unitários vão juntos pelo `deslocamentos_varios` (o mesmo erro do resolver_snapshot)
    ss = NS(resolver_snapshot=resolver, deslocamentos_varios=lambda s, casos, nos: [resolver(s, c) for c in casos],
            Bloqueado=type("Bloqueado", (Exception,), {}))
    assert ml._calcular(snap, "pav", 0, (0.0, 0.0), 0.5, "A1", ss) is None
    assert bool(_avisos(caplog)) is registra


def test_reserva_conta_a_entidade_que_nao_copia(monkeypatch):
    from estructo.tqs import reserva_dxf as rd
    doc = ezdxf.new()
    linha = doc.modelspace().add_line((0, 0), (100, 0), dxfattribs={"layer": "0"})

    class Ruim:
        dxf = NS(get=lambda k, d=None: "0")

        def dxftype(self):
            return "HATCH"

        def copy(self):
            raise ezdxf.DXFTypeError("cópia não suportada")
    monkeypatch.setattr(rd, "_titulos_do_arquivo", lambda des: [])
    monkeypatch.setattr(rd, "moldura_do_titulo", lambda des, reg: None)
    monkeypatch.setattr(rd, "_maior_que", lambda e, lx, ly: False)
    lei = NS(caixa=(-10.0, -10.0, 200.0, 50.0), nome="S1", escala=1.0, escala_desenho=50, camadas_barras=())
    reg = NS(x=0.0, y=0.0, altura=5.0)
    des = NS(documento=doc, entidades=[(linha, (0.0, 0.0)), (Ruim(), (10.0, 0.0))])
    fora: list = []
    d = rd.documento_da_reserva(lei, reg, des, "armadura_fundacao", fora)
    assert d is not None and fora == ["HATCH: DXFTypeError"]
    assert rd.pendencia_descartadas(fora) == ("1 entidade do desenho do TQS não foi lida (1 HATCH): o detalhe "
                                              "importado pode estar sem elas")
    assert rd.pendencia_descartadas(["HATCH: x", "MTEXT: y", "HATCH: z"]).startswith(
        "3 entidades do desenho do TQS não foram lidas (2 HATCH, 1 MTEXT)")


def test_textos_da_laje_recusa_registrada(caplog):
    from estructo.aplicacoes import laje_desenho as ld
    caplog.set_level(logging.DEBUG)
    ld._recusada("opção de texto", ZeroDivisionError("divisão"))
    assert not _avisos(caplog)
    ld._recusada("opção de texto", TypeError("argumento a mais"))
    assert len(_avisos(caplog)) == 1
