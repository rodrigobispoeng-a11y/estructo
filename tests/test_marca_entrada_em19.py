"""EM.19 (14/12/2026, Eng. Rodrigo: «trabalhe nesses cortes de tempos até atingirmos as metas de desempenho avançada»):
a planta, o corte e as notas refeitos ao emitir guardam a marca do que os fez (`planta_folha.entrada_do_modelo`: o
modelo sem os desenhos das folhas, a versão do programa e a tabela de camadas; mais a escala e a locação da vista). A
emissão seguinte com a mesma marca não refaz o desenho (OBRA-7: ~90 s de processador por emissão). A assinatura do
desenho arredonda os números a 6 casas (ruído de 1e-11 entre a planta gerada e a refeita) e lê as hachuras de arestas
pelos valores (antes, o `repr` trazia o endereço do objeto e a hachura nunca era «a mesma»).

Oráculos: a contagem de chamadas da conta do desenho (zero na 2ª emissão com o modelo igual; de novo depois de mudar o
modelo) e os arquivos da 2ª emissão iguais aos da 1ª (DXF entidade por entidade; PDF fora a data e o ID).
"""
from __future__ import annotations

import os

import ezdxf

from estructo.desenho import emitir as emt
from estructo.desenho import planta_folha as plf
from estructo.modelo import comandos as cm
from tests.test_emitir_refazer_em15 import _com_formas, _iguais
from tests.test_planta_corte_na_folha_27_11 import _retangulo

CONTAGEM = "ESTRUCTO_TESTE_EM19_CONTAGEM"


def desenho_contado(projeto, edificio, folha, vista, doc):
    """A conta do refazer (módulo, para ir em pickle aos processos): conta a chamada num arquivo e refaz a planta (o
    corte e as notas saem iguais aos guardados)."""
    with open(os.environ[CONTAGEM], "a") as saida:
        saida.write(f"{doc.tipo}\n")
    return _retangulo(12000, 6000, "FORMA-NOVA") if plf.e_planta(doc) else plf.dxf_do_documento(doc)


def _chamadas(caminho) -> int:
    return len(open(caminho).read().split()) if os.path.exists(caminho) else 0


def _hachura(x, arestas=False):
    doc = ezdxf.new()
    h = doc.modelspace().add_hatch(color=1)
    if arestas:
        p = h.paths.add_edge_path()
        p.add_line((0, 0), (x, 0))
        p.add_arc((0, 0), x, 0, 90)
        p.add_line((0, x), (0, 0))
    else:
        h.paths.add_polyline_path([(0, 0), (x, 0), (x, 1500), (0, 1500)], is_closed=True)
    return doc


def test_assinatura_sem_ruido_e_com_hachura_de_arestas():
    assert plf._assinatura(_hachura(33475.0)) == plf._assinatura(_hachura(33474.99999999999))
    assert plf._assinatura(_hachura(33475.0)) != plf._assinatura(_hachura(33475.1))
    # a hachura de arestas: dois desenhos iguais feitos à parte, e o lido de volta do texto gravado
    a, b = _hachura(2000.0, arestas=True), _hachura(2000.0, arestas=True)
    assert plf._assinatura(a) == plf._assinatura(b)
    assert plf._assinatura_do_texto(plf._texto_dxf(a)) == plf._assinatura(a)
    assert plf._assinatura(a) != plf._assinatura(_hachura(2100.0, arestas=True))


def test_assinatura_gravada_de_antes_e_relida():
    """A assinatura gravada na conta de antes (sem a versão) não vale: a do texto é lida de novo."""
    dxf = _hachura(33475.0)
    aplicacao = {"dxf": plf._texto_dxf(dxf)}
    aplicacao["assinatura"] = [plf._sha1_do_texto(aplicacao["dxf"]), "conta-de-antes"]
    assert plf._assinatura_guardada(aplicacao) == plf._assinatura(dxf)
    assert plf._texto_e_assinatura(dxf)["assinatura"][2] == plf.VERSAO_ASSINATURA


def test_marca_muda_com_o_modelo_e_nao_com_as_folhas():
    projeto, e = _com_formas()
    marca = plf.entrada_do_modelo(projeto, e, "camadas")
    # mexer nos desenhos das folhas (documentos, vistas) não muda a marca
    planta = next(d for d in e.documentos if plf.e_planta(d))
    cm.aplicar(e, plf.trocar_dxf(e, planta.id, _retangulo(12000, 6000, "FORMA-NOVA")))
    v = e.vistas_folha[0]
    v.posicao = (v.posicao[0] + 10.0, v.posicao[1])
    assert plf.entrada_do_modelo(projeto, e, "camadas") == marca
    # a tabela de camadas, o modelo e os critérios mudam
    assert plf.entrada_do_modelo(projeto, e, "outras") != marca
    pav = next(p for p in e.pavimentos if p.nome == "Tipo")
    pav.nome = "Tipo B"
    assert plf.entrada_do_modelo(projeto, e, "camadas") != marca
    pav.nome = "Tipo"
    assert plf.entrada_do_modelo(projeto, e, "camadas") == marca
    projeto.criterios_pranchas.texto_minimo_corte += 0.5
    assert plf.entrada_do_modelo(projeto, e, "camadas") != marca


def test_chave_pela_escala_e_pela_locacao():
    _projeto, e = _com_formas()
    v = next(x for x in e.vistas_folha if plf.e_planta(next(d for d in e.documentos if d.id == x.documento_id)))
    doc = next(d for d in e.documentos if d.id == v.documento_id)
    folha = next(f for f in e.folhas if f.id == v.folha_id)
    chave = plf.chave_de_entrada("m", doc, v, folha)
    assert plf.chave_de_entrada(None, doc, v, folha) is None
    assert plf.chave_de_entrada("m2", doc, v, folha) != chave
    v.escala += 25
    assert plf.chave_de_entrada("m", doc, v, folha) != chave


def test_refazer_no_processo_so_uma_vez_com_o_mesmo_modelo(tmp_path, monkeypatch):
    contagem = tmp_path / "contagem.txt"
    monkeypatch.setenv(CONTAGEM, str(contagem))
    monkeypatch.setattr(emt, "MINIMO_DE_FOLHAS_POR_PROCESSO", 1)
    monkeypatch.setattr(emt._Paralelo, "pegar", lambda self, com_refazer: None)
    projeto, e = _com_formas()

    def emitir(pasta):
        r = emt.emitir(projeto, e, [f.id for f in e.folhas], pasta, "14/12/2026",
                       gravar_planta=lambda pav, caminho: open(caminho, "w").close(), processos=2,
                       desenho_no_processo=desenho_contado, entrada=plf.entrada_do_modelo(projeto, e))
        for dif in r.trocas:                         # como a tela: as trocas e as marcas entram no modelo
            cm.aplicar(e, dif)
        return r

    primeira = emitir(tmp_path / "um")
    n = _chamadas(contagem)
    assert n > 0 and primeira.trocas
    assert all("entrada" in (d.aplicacao or {}) for d in e.documentos if plf.e_planta(d))
    segunda = emitir(tmp_path / "dois")
    assert _chamadas(contagem) == n                   # nada refeito: o modelo é o mesmo
    assert not segunda.trocas
    _iguais(primeira, segunda)
    pav = next(p for p in e.pavimentos if p.nome == "Tipo")
    pav.nome = "Tipo B"                               # o modelo mudou: refaz de novo
    emitir(tmp_path / "tres")
    assert _chamadas(contagem) > n


def test_desenho_igual_ganha_so_a_marca(tmp_path, monkeypatch):
    """O refeito igual ao guardado não troca o desenho: a diferença só grava a marca."""
    contagem = tmp_path / "contagem.txt"
    monkeypatch.setenv(CONTAGEM, str(contagem))
    projeto, e = _com_formas()
    planta = next(d for d in e.documentos if plf.e_planta(d))
    cm.aplicar(e, plf.trocar_dxf(e, planta.id, _retangulo(12000, 6000, "FORMA-NOVA")))
    texto = next(d for d in e.documentos if d.id == planta.id).aplicacao["dxf"]
    monkeypatch.setattr(emt, "_DESENHO_DO_PROCESSO", desenho_contado)
    folha = next(f for f in e.folhas if any(v.documento_id == planta.id and v.folha_id == f.id
                                             for v in e.vistas_folha))
    trocas = emt._refazer_aqui(projeto, e, folha, [planta.id], "marca")
    assert len(trocas) == 1
    depois = next(d for d in e.documentos if d.id == planta.id)
    assert depois.aplicacao["dxf"] == texto and depois.aplicacao["entrada"]
    assert emt._refazer_aqui(projeto, e, folha, [planta.id], "marca") == []
    assert _chamadas(contagem) == 1
    assert len(emt._refazer_aqui(projeto, e, folha, [planta.id], "outra")) == 1


def test_processos_da_emissao_pela_menor_memoria_da_obra(monkeypatch):
    """A 2ª emissão não perde processos porque a janela cresceu na 1ª: a conta usa a menor memória vista na obra."""
    from types import SimpleNamespace

    from estructo import processos_trabalho as pt
    from estructo_ui.principal.referencias import ReferenciasExternasMixin
    leituras = iter([900.0, 1900.0])
    monkeypatch.setattr(pt, "memoria_deste_processo_mb", lambda: next(leituras))
    janela = SimpleNamespace(projeto=object())
    medir = ReferenciasExternasMixin._memoria_da_obra_mb
    assert medir(janela) == 900.0
    assert medir(janela) == 900.0                    # a janela cresceu para 1,9 GB: continua 0,9
    # 3 GB / (0,8 × 0,9 GB) = 4, ficam os 3 pedidos; com 1,9 GB seria 1 (EM.20)
    assert pt.processos_da_emissao(3, 15000.0, 900.0) == 3
    assert pt.processos_da_emissao(3, 15000.0, 1900.0) == 1
    janela.projeto = object()                        # outra obra: mede de novo
    monkeypatch.setattr(pt, "memoria_deste_processo_mb", lambda: 1500.0)
    assert medir(janela) == 1500.0
