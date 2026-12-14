"""EM.15 (14/12/2026, Eng. Rodrigo: «trabalhe nesses cortes de tempos até atingirmos as metas de desempenho avançada»;
metas no cartão de 14/12: 0,3 s por folha e no máximo 3 GB a mais na emissão).

1. As plantas, cortes e notas das folhas são refeitos DENTRO da emissão (`emitir(refazer=...)`): as folhas que não
   levam esses desenhos vão aos processos antes do refazer, e as que levam vão depois, com os desenhos refeitos junto
   (o processo recebeu o projeto antes). A folha de fôrmas com vistas também vai ao processo.
   Oráculo: o caminho de antes, à mão: refazer primeiro e emitir tudo num processo só. Mesmos arquivos, na mesma
   ordem, com o mesmo conteúdo (DXF entidade por entidade; PDF fora a data e o ID), mesmos avisos e folhas emitidas.
2. `por_id` dos documentos sob demanda monta só o documento pedido, e dá o mesmo que `{d.id: d for d in ...}`
   (o último do mesmo id vale, como no dicionário).
"""
from __future__ import annotations

import copy
from pathlib import Path

from estructo.desenho import emitir as emt
from estructo.desenho import gerar_folhas as gf
from estructo.desenho import planta_folha as plf
from estructo.modelo import comandos as cm
from estructo.modelo import documentos_sob_demanda as dsd
from estructo.modelo.pranchas import CriteriosPranchas
from tests.test_emitir_p7l import _montado
from tests.test_emitir_paralelo_em14 import _entidades, _pdf
from tests.test_planta_corte_na_folha_27_11 import _retangulo


def _com_formas():
    projeto, e, _s1 = _montado()
    pav = next(p for p in e.pavimentos if p.nome == "Tipo")
    r = gf.gerar(e, {"formas"}, [pav.id], CriteriosPranchas(), planta=lambda pid: (_retangulo(10000, 6000), 50),
                 corte=lambda pid: _retangulo(30000, 40000, "CORTE"))
    e.folhas.extend(r.novas)
    cm.aplicar(e, r.diferenca)
    return projeto, e


def _refazer(e):
    planta = next(d for d in e.documentos if plf.e_planta(d))
    cm.aplicar(e, plf.trocar_dxf(e, planta.id, _retangulo(12000, 6000, "FORMA-NOVA")))


def _emitir(projeto, e, pasta, processos, refazer=None):
    def planta(pav, caminho):                                         # o gravador da tela
        open(caminho, "w").close()
    return emt.emitir(projeto, e, [f.id for f in e.folhas], pasta, "14/12/2026", gravar_planta=planta,
                      processos=processos, refazer=refazer)


def _iguais(a, b):
    assert [Path(p).name for p in a.arquivos] == [Path(p).name for p in b.arquivos]
    assert [x.replace(str(Path(b.pasta)), str(Path(a.pasta))) for x in b.avisos] == a.avisos
    assert a.emitidas == b.emitidas
    assert [(f.id, f.status, f.rotulo_revisao) for f in a.folhas] == [(f.id, f.status, f.rotulo_revisao)
                                                                     for f in b.folhas]
    for x, y in zip(a.arquivos, b.arquivos):
        if x.endswith(".dxf") and Path(x).stat().st_size:
            assert _entidades(x) == _entidades(y), Path(x).name
        elif x.endswith(".pdf"):
            assert _pdf(x) == _pdf(y), Path(x).name


def test_refazer_dentro_da_emissao_com_processos_sai_igual_ao_de_antes(tmp_path, monkeypatch):
    projeto, e = _com_formas()
    antes = copy.deepcopy(projeto)
    e_antes = antes.edificios[0]
    _refazer(e_antes)                                                 # o caminho de antes: refazer, depois emitir
    oraculo = _emitir(antes, e_antes, tmp_path / "um", 1)

    monkeypatch.setattr(emt, "MINIMO_DE_FOLHAS_POR_PROCESSO", 1)
    passos = []
    original = emt._Paralelo.enviar

    def enviar(self, edificio_id, alvo, caminhos, criterios, titulo, desenhos=(), *resto):
        # EM.20: a tarefa leva todos os documentos da folha; aqui, os desenhos da tela entre eles
        passos.append(("enviar", alvo.conteudo, sorted(d.tipo for d in map(emt._leve, desenhos)
                                                       if plf.e_desenho_da_tela(d))))
        return original(self, edificio_id, alvo, caminhos, criterios, titulo, desenhos, *resto)
    monkeypatch.setattr(emt._Paralelo, "enviar", enviar)
    r = _emitir(projeto, e, tmp_path / "dois", 2, refazer=lambda: (passos.append(("refazer",)), _refazer(e)))
    # a armadura (sem desenho da tela) vai antes do refazer; a fôrmas com vistas vai depois, com a planta refeita
    assert passos[0] == ("enviar", "Armação de fundações", [])
    assert passos[1] == ("refazer",)
    formas = [p for p in passos[2:] if p[0] == "enviar" and p[1] == "Formas"]
    assert formas and plf.TIPO_PLANTA in formas[0][2]
    _iguais(oraculo, r)
    # a planta refeita mudou o desenho: sem o refazer, a folha de fôrmas sairia diferente (o teste vê a troca)
    projeto3, e3 = _com_formas()
    sem = _emitir(projeto3, e3, tmp_path / "tres", 1)
    dxfs = [k for k, p in enumerate(oraculo.arquivos) if p.endswith(".dxf") and Path(p).stat().st_size]
    assert any(_entidades(oraculo.arquivos[k]) != _entidades(sem.arquivos[k]) for k in dxfs)


def test_refazer_num_processo_so_corre_antes_de_tudo(tmp_path):
    projeto, e = _com_formas()
    antes = copy.deepcopy(projeto)
    _refazer(antes.edificios[0])
    oraculo = _emitir(antes, antes.edificios[0], tmp_path / "um", 1)
    r = _emitir(projeto, e, tmp_path / "dois", 1, refazer=lambda: _refazer(e))
    _iguais(oraculo, r)


def test_por_id_monta_so_o_pedido():
    class Doc:
        def __init__(self, id_, nome):
            self.id, self.nome = id_, nome
    lista = dsd.ListaDocumentos()
    lista.extend([Doc("a", 1), Doc("b", 2), Doc("a", 3)])            # «a» repetido: vale o último
    pendente = dsd.Pendente({"id": "c"}, "doc[3]")
    list.append(lista, pendente)
    docs = dsd.por_id(lista)
    assert docs["a"].nome == 3 and docs.get("b").nome == 2 and docs.get("z") is None and "c" in docs
    assert set(docs) == {"a", "b", "c"} and len(docs) == 3
    assert list.__getitem__(lista, 3) is pendente                    # ninguém pediu «c»: continua sem montar
    assert dsd.por_id([Doc("x", 1)])["x"].nome == 1                  # lista comum: o dicionário
