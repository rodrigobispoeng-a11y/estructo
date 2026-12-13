"""PG.55 (13/12/2026, item 10b do 3º ranking de desempenho): as folhas emitidas em processos de trabalho dão os mesmos
arquivos (byte a byte, fora a data de criação do PDF), os mesmos avisos e as mesmas revisões, na mesma ordem, que a
emissão numa linha só."""
from __future__ import annotations

import re
from pathlib import Path

import ezdxf

from estructo.desenho import emitir as emt
from estructo.modelo import emissao as em
from tests.test_detalhes_arvore_p7i import _pav
from tests.test_emitir_p7l import _montado


def _gravar_planta(pav, caminho):
    doc = ezdxf.new()
    doc.modelspace().add_line((0, 0), (16, 10))
    doc.modelspace().add_text(pav[:8], dxfattribs={"height": 0.5}).set_placement((1, 1))
    doc.saveas(caminho)
    return 50


def _caso():
    projeto, e, s1 = _montado()
    for nome in ("Tipo", "Fundação"):
        e.folhas.append(em.Folha(f"Fôrmas {nome} 2", "Formas", "A1", _pav(e, nome).id, fase=em.LIBERADO_OBRA))
    e.folhas.append(em.Folha("Vazia", "Armação de vigas"))
    return projeto, e


def _conteudo(caminho: str) -> bytes:
    dados = Path(caminho).read_bytes()
    # o DXF leva GUIDs novos e a hora (ezdxf: $FINGERPRINTGUID, $VERSIONGUID, $TDCREATE…, «versão @ hora») a cada
    # gravação, também numa linha só
    # a ordem das classes na seção CLASSES segue a ordem em que o processo importou as entidades do ezdxf (um processo
    # que nasce vazio, como no Windows, importa em outra ordem): compara o conjunto delas
    m = re.search(rb"\n  2\nCLASSES\n(.*?)\n  0\nENDSEC", dados, re.S)
    if m:
        classes = sorted(m.group(1).split(b"\n  0\nCLASS\n"))
        dados = dados[:m.start(1)] + b"|".join(classes) + dados[m.end(1):]
    dados = re.sub(rb"\{[0-9A-F]{8}-[0-9A-F]{4}-[0-9A-F]{4}-[0-9A-F]{4}-[0-9A-F]{12}\}", b"", dados)
    dados = re.sub(rb"\d+\.\d+\.\d+ @ \d{4}-\d\d-\d\dT[0-9:.+]+", b"", dados)
    dados = re.sub(rb"(\$TD\w+\r?\n *40\r?\n)[0-9.]+", rb"\1", dados)
    # o PDF leva a hora em que foi gravado (reportlab) e o identificador tirado dela
    dados = re.sub(rb"/(CreationDate|ModDate) \(D:[^)]*\)", b"", dados)
    return re.sub(rb"/ID\s*\n?\[<[0-9a-fA-F]+><[0-9a-fA-F]+>\]", b"", dados)


def test_emissao_em_processos_igual_a_de_uma_linha(tmp_path):
    projeto, e = _caso()
    ids = [f.id for f in e.folhas]
    um = emt.emitir(projeto, e, ids, tmp_path / "um", "13/12/2026", gravar_planta=_gravar_planta)
    tres = emt.emitir(projeto, e, ids, tmp_path / "tres", "13/12/2026", gravar_planta=_gravar_planta, processos=3)
    assert len(um.arquivos) == 8 and any("vazia" in a for a in um.avisos)
    assert [Path(a).name for a in tres.arquivos] == [Path(a).name for a in um.arquivos]
    assert tres.avisos == um.avisos and tres.emitidas == um.emitidas and tres.folhas == um.folhas
    for a, b in zip(um.arquivos, tres.arquivos):
        assert _conteudo(a) == _conteudo(b), Path(a).name


def test_poucas_folhas_nao_abrem_processos(tmp_path, monkeypatch):
    import concurrent.futures as cf
    projeto, e = _caso()
    monkeypatch.setattr(cf, "ProcessPoolExecutor", None)        # abrir um pool aqui quebraria
    r = emt.emitir(projeto, e, [e.folhas[0].id], tmp_path, "13/12/2026", processos=4)
    assert len(r.arquivos) == 2


def test_emissao_em_processos_spawn_igual(tmp_path):
    """Como no Windows: processos que nascem vazios (spawn) dão os mesmos arquivos."""
    import multiprocessing
    antes = multiprocessing.get_start_method(allow_none=True)
    projeto, e = _caso()
    ids = [f.id for f in e.folhas]
    um = emt.emitir(projeto, e, ids, tmp_path / "um", "13/12/2026", gravar_planta=_gravar_planta)
    multiprocessing.set_start_method("spawn", force=True)
    try:
        tres = emt.emitir(projeto, e, ids, tmp_path / "tres", "13/12/2026", gravar_planta=_gravar_planta,
                          processos=3)
    finally:
        multiprocessing.set_start_method(antes, force=True)
    assert [Path(a).name for a in tres.arquivos] == [Path(a).name for a in um.arquivos]
    assert tres.avisos == um.avisos and tres.emitidas == um.emitidas
    for a, b in zip(um.arquivos, tres.arquivos):
        assert _conteudo(a) == _conteudo(b), Path(a).name
