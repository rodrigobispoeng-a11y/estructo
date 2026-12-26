"""Revisão do código, V3 e V4 (10/12/2026): os caches do IFC de coordenação e das miniaturas têm limite.

V3: cada versão salva de cada IFC ficava na memória (malhas + arquivo do IfcOpenShell aberto). Agora fica só a versão
atual de cada arquivo, até `MAX_ARQUIVOS`, e `esquecer()` (chamado ao trocar de projeto) solta tudo.
V4: as miniaturas dos detalhes guardam só as `MAX_MINIATURAS` usadas por último.
"""

import os
from types import SimpleNamespace

from estructo.bim import leitura_ifc as li


def _ler_falso(lidos):
    def ler(caminho, chave=None):
        lidos.append(caminho)
        li._arquivos[chave] = object()
        return [caminho]
    return ler


def test_ifc_regravado_solta_a_versao_antiga(tmp_path, monkeypatch):
    li.esquecer()
    lidos = []
    monkeypatch.setattr(li, "_ler", _ler_falso(lidos))
    a = tmp_path / "arq.ifc"
    a.write_text("v1")
    li._ler_cache(str(a))
    li._ler_cache(str(a))
    assert lidos == [str(a)]                       # segunda vez vem do cache
    a.write_text("versão 2, maior")
    os.utime(a, (1, 2_000_000_000))
    li._ler_cache(str(a))
    assert len(lidos) == 2 and len(li._cache) == 1 and len(li._arquivos) == 1
    li.esquecer()
    assert not li._cache and not li._arquivos


def test_ifc_guarda_so_os_usados_por_ultimo(tmp_path, monkeypatch):
    li.esquecer()
    lidos = []
    monkeypatch.setattr(li, "_ler", _ler_falso(lidos))
    caminhos = []
    for k in range(li.MAX_ARQUIVOS + 3):
        c = tmp_path / f"m{k}.ifc"
        c.write_text(str(k))
        caminhos.append(str(c))
        li._ler_cache(str(c))
        li._ler_cache(caminhos[0])                 # o primeiro continua em uso: não sai
    assert len(li._cache) == li.MAX_ARQUIVOS and len(li._arquivos) == li.MAX_ARQUIVOS
    assert any(k[0] == os.path.abspath(caminhos[0]) for k in li._cache)
    assert not any(k[0] == os.path.abspath(caminhos[1]) for k in li._cache)
    li.esquecer()


def test_miniaturas_limitadas(qapp, monkeypatch):
    from estructo_ui.folha import miniatura_documento as md
    md._CACHE.clear()
    monkeypatch.setattr(md, "MAX_MINIATURAS", 5)

    class Doc(SimpleNamespace):
        def visiveis(self):
            return []

    docs = [Doc(id=f"d{k}", revisao=0, objetos=[], tipo="viga") for k in range(8)]
    primeira = md.miniatura_do_documento(docs[0])
    for d in docs[1:]:
        md.miniatura_do_documento(d)
        assert md.miniatura_do_documento(docs[0]) is primeira    # a mais usada fica
    assert len(md._CACHE) == 5
    md._CACHE.clear()
