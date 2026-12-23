"""EM.16 (14/12/2026, Eng. Rodrigo: «trabalhe nesses cortes de tempos até atingirmos as metas de desempenho avançada»):
os processos da emissão refazem a planta, o corte e as notas da folha que gravam (`emitir(desenho_no_processo=)`); o
refazer da tela fica só com o resto, e as trocas voltam em `resultado.trocas` para quem emitiu aplicar no modelo.

Oráculo: o caminho de antes, à mão: refazer primeiro (a mesma conta de desenho, aqui) e emitir tudo num processo só.
Mesmos arquivos e conteúdo (DXF entidade por entidade; PDF fora a data e o ID), mesmos avisos, folhas emitidas e, com
as trocas aplicadas, os mesmos documentos no modelo. A folha que a planta refeita faz sobrepor trava igual.
"""
from __future__ import annotations

import copy

from estructo.desenho import emitir as emt
from estructo.desenho import planta_folha as plf
from estructo.modelo import comandos as cm
from tests.test_emitir_refazer_em15 import _com_formas, _emitir, _iguais
from tests.test_planta_corte_na_folha_27_11 import _retangulo


def desenho_novo(projeto, edificio, folha, vista, doc):
    """A conta do refazer levada ao processo (módulo, para ir em pickle): a planta refeita mais larga."""
    return _retangulo(12000, 6000, "FORMA-NOVA") if plf.e_planta(doc) else None


def desenho_enorme(projeto, edificio, folha, vista, doc):
    """A planta refeita que não cabe mais na folha: a folha trava."""
    return _retangulo(900000, 600000, "FORMA-NOVA") if plf.e_planta(doc) else None


def _refazer_com(e, conta, folhas=None):
    folha_de = {f.id: f for f in e.folhas}
    for v in [x for x in e.vistas_folha if folhas is None or x.folha_id in folhas]:
        doc = next(d for d in e.documentos if d.id == v.documento_id)
        dxf = conta(None, e, folha_de[v.folha_id], v, doc)
        if dxf is not None and not plf.mesmo_desenho(doc, dxf):
            cm.aplicar(e, plf.trocar_dxf(e, doc.id, dxf))


def _documentos(e):
    """Os documentos com o desenho pela assinatura (o texto do DXF muda a data e os identificadores a cada gravação)."""
    def chave(d):
        a = d.aplicacao or {}
        if not plf.e_desenho_da_tela(d):
            return repr(sorted(a.items()))
        resto = {k: v for k, v in a.items() if k not in ("dxf", "assinatura", "objetos")}
        return repr((plf._assinatura_guardada(a), sorted(resto.items()), [o.primitiva.pontos for o in d.objetos]))
    return sorted((d.id, d.tipo, chave(d)) for d in e.documentos)


def _caso(tmp_path, monkeypatch, conta, pegar=False):
    projeto, e = _com_formas()
    antes = copy.deepcopy(projeto)
    _refazer_com(antes.edificios[0], conta)                         # o caminho de antes: refazer, depois emitir
    oraculo = _emitir(antes, antes.edificios[0], tmp_path / "um", 1)

    monkeypatch.setattr(emt, "MINIMO_DE_FOLHAS_POR_PROCESSO", 1)
    if not pegar:                                                   # o principal não pega folhas da fila
        monkeypatch.setattr(emt._Paralelo, "pegar", lambda self, com_refazer: None)
    passos = []
    original = emt._Paralelo.enviar

    def enviar(self, edificio_id, alvo, caminhos, criterios, titulo, desenhos=(), refazer_ids=(), vistas=()):
        passos.append(("enviar", alvo.conteudo, tuple(refazer_ids)))
        if pegar and alvo.conteudo == "Formas":                    # na fila sem processo livre: o principal pega
            from concurrent.futures import Future
            futuro = Future()
            self.tarefas.append((futuro, (edificio_id, alvo, caminhos, criterios, titulo, desenhos, refazer_ids, vistas)))
            self.enviadas += 1
            return futuro
        return original(self, edificio_id, alvo, caminhos, criterios, titulo, desenhos, refazer_ids, vistas)
    monkeypatch.setattr(emt._Paralelo, "enviar", enviar)

    def refazer_daqui(excluir=frozenset(), folhas=None):
        passos.append(("refazer", tuple(sorted(excluir)), folhas))
        if folhas is not None:                                      # a folha pega da fila: refeita aqui, no modelo
            _refazer_com(e, conta, set(folhas))
    r = emt.emitir(projeto, e, [f.id for f in e.folhas], tmp_path / "dois", "14/12/2026",
                   gravar_planta=lambda pav, caminho: open(caminho, "w").close(), processos=2,
                   refazer=refazer_daqui, desenho_no_processo=conta)
    return projeto, e, antes, oraculo, r, passos


def test_planta_refeita_no_processo_sai_igual_ao_refazer_daqui(tmp_path, monkeypatch):
    projeto, e, antes, oraculo, r, passos = _caso(tmp_path, monkeypatch, desenho_novo)
    planta = next(d for d in e.documentos if plf.e_planta(d))
    # a folha de fôrmas vai primeiro, com a planta para refazer lá; o refazer daqui não refaz a planta
    assert passos[0][0] == "enviar" and passos[0][1] == "Formas" and planta.id in passos[0][2]
    refazer = next(p for p in passos if p[0] == "refazer")
    assert planta.id in refazer[1]
    _iguais(oraculo, r)
    assert r.trocas                                                 # a planta mudou: a troca volta para o modelo
    for d in r.trocas:
        cm.aplicar(e, d)
    assert _documentos(e) == _documentos(antes.edificios[0])


def test_folha_que_passa_a_sobrepor_trava_igual(tmp_path, monkeypatch):
    projeto, e, antes, oraculo, r, passos = _caso(tmp_path, monkeypatch, desenho_enorme)
    assert any("emissão travada" in a for a in oraculo.avisos)
    _iguais(oraculo, r)
    for d in r.trocas:
        cm.aplicar(e, d)
    assert _documentos(e) == _documentos(antes.edificios[0])


def test_sem_processos_a_conta_fica_com_o_refazer_daqui(tmp_path):
    projeto, e = _com_formas()
    chamadas = []
    r = emt.emitir(projeto, e, [f.id for f in e.folhas], tmp_path, "14/12/2026",
                   gravar_planta=lambda pav, caminho: open(caminho, "w").close(), processos=1,
                   refazer=lambda *a: chamadas.append(a), desenho_no_processo=desenho_novo)
    assert chamadas == [()] and r.trocas == []


def test_folha_pega_da_fila_pelo_principal_sai_igual(tmp_path, monkeypatch):
    projeto, e, antes, oraculo, r, passos = _caso(tmp_path, monkeypatch, desenho_novo, pegar=True)
    formas = next(f for f in e.folhas if f.conteudo == "Formas")
    assert ("refazer", (), [formas.id]) in passos                   # refeita aqui, pelo refazer da tela
    _iguais(oraculo, r)
    assert r.trocas == []                                           # já está no modelo
    assert _documentos(e) == _documentos(antes.edificios[0])


def test_processos_pela_meta_de_memoria():
    from estructo import processos_trabalho as pt
    # EM.20: OBRA-7 aberta com 900 MB: cada processo ~0,8 × 900 = 720 MB; 3000 // 720 = 4, ficam os 3 pedidos
    assert pt.processos_da_emissao(3, 15000.0, 900.0) == 3
    # obra aberta com 1600 MB: 1280 MB cada; 3000 // 1280 = 2
    assert pt.processos_da_emissao(3, 15000.0, 1600.0) == 2
    assert pt.processos_da_emissao(3, 15000.0, 520.0) == 3
    assert pt.processos_da_emissao(3, 1000.0, 520.0) == 1            # 600 // 416 = 1
    assert pt.processos_da_emissao(3, None, None) == 3               # sem leitura: os pedidos
