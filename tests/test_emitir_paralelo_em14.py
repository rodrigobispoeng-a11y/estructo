"""EM.14 (13/12/2026, Eng. Rodrigo «Pode fazer»: emitir as folhas em paralelo). As folhas com vistas são montadas e
gravadas em processos de trabalho; a folha de planta, o memorial e as perspectivas seguem no processo principal.
OBRA-3, 36 folhas em DXF e PDF, 4 processadores: 41 → 21,5 s, os 30 DXF e 30 PDF iguais.

Oráculo: a mesma emissão com um processo (a de antes): os mesmos arquivos, na mesma ordem, com o mesmo conteúdo
(DXF entidade por entidade; PDF fora a data e o ID), os mesmos avisos e as mesmas folhas emitidas.
"""
from __future__ import annotations

import re
from pathlib import Path

import ezdxf

from estructo.desenho import arvore_detalhes as ad
from estructo.desenho import emitir as emt
from estructo.modelo import comandos as cm
from estructo.modelo import emissao as em
from tests.test_emitir_p7l import _montado


def _entidades(caminho):
    d = ezdxf.readfile(caminho)
    sem = ("handle", "owner")
    return ([(e.dxftype(), repr(sorted((k, v) for k, v in e.dxfattribs().items() if k not in sem)))
             for e in d.modelspace()]
            + [(b.name, e.dxftype(), repr(sorted((k, v) for k, v in e.dxfattribs().items() if k not in sem)))
               for b in d.blocks for e in b])


def _pdf(caminho):
    s = Path(caminho).read_bytes()
    return re.sub(rb"/ID\s*\[[^\]]*\]", b"", re.sub(rb"\(D:[^)]*\)", b"", s))


def _emitir(projeto, e, pasta, processos):
    def planta(pav, caminho):                                         # o gravador da tela
        open(caminho, "w").close()

    return emt.emitir(projeto, e, [f.id for f in e.folhas], pasta, "13/12/2026", gravar_planta=planta,
                      processos=processos)


def test_folhas_em_processos_saem_iguais_a_uma_por_vez(tmp_path, monkeypatch):
    projeto, e, _ = _montado()
    e.folhas.insert(1, em.Folha("Vigas", "Armação de vigas", "A1", e.folhas[1].pavimento_id, fase=em.LIBERADO_OBRA))
    v1 = next(d for d in e.documentos if d.nome == "V1")
    cm.aplicar(e, ad.puxar(e, e.folhas[1].id, [v1.id]).diferenca)
    um = _emitir(projeto, e, tmp_path / "um", 1)
    monkeypatch.setattr(emt, "MINIMO_DE_FOLHAS_POR_PROCESSO", 1)
    enviadas = []
    original = emt._Paralelo.enviar

    def contar(self, *a):
        futuro = original(self, *a)
        enviadas.append(futuro is not None)
        return futuro

    monkeypatch.setattr(emt._Paralelo, "enviar", contar)
    dois = _emitir(projeto, e, tmp_path / "dois", 2)
    assert enviadas == [True, True]                                  # as duas folhas com vistas foram aos processos
    assert [Path(p).name for p in dois.arquivos] == [Path(p).name for p in um.arquivos]
    assert len([p for p in um.arquivos if p.endswith(".dxf")]) >= 3
    assert [a.replace("/dois/", "/um/").replace("\\dois\\", "\\um\\") for a in dois.avisos] == um.avisos
    assert dois.emitidas == um.emitidas
    assert [(f.id, f.status, f.rotulo_revisao) for f in dois.folhas] == [(f.id, f.status, f.rotulo_revisao)
                                                                         for f in um.folhas]
    for a, b in zip(um.arquivos, dois.arquivos):
        if a.endswith(".dxf") and Path(a).stat().st_size:
            assert _entidades(a) == _entidades(b), Path(a).name
        elif a.endswith(".pdf"):
            assert _pdf(a) == _pdf(b), Path(a).name


def test_poucas_folhas_ficam_num_processo_so():
    assert emt._Paralelo(None, 6, 3).n == 1                   # 3 folhas: não vale abrir processos
    assert emt._Paralelo(None, 6, 30).n == 6
    assert emt._Paralelo(None, 1, 30).n == 1


def test_processos_cabem_na_memoria_livre():
    """Oráculo à mão: 60 % da memória livre dividida pela memória de cada processo, arredondada para baixo."""
    from estructo import processos_trabalho as pt
    assert pt.processos_pela_memoria(3, 15000.0, 2300.0) == 3       # 9000 // 2300 = 3
    assert pt.processos_pela_memoria(6, 15000.0, 2300.0) == 3
    assert pt.processos_pela_memoria(6, 1700.0, 2300.0) == 1        # 1020 // 2300 = 0 → 1
    assert pt.processos_pela_memoria(4, None, 2300.0) == 4          # sem leitura da memória livre
    assert pt.memoria_deste_processo_mb() is None or pt.memoria_deste_processo_mb() > 10
