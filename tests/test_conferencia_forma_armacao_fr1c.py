"""FR.1c (05/12/2026): conferência fôrma × armação (procedimento França 9999, D-1060). Só leitura do modelo, dos
documentos e da obra; o oráculo é o edifício-exemplo modificado à mão no teste.

Exemplo: 27 documentos (7 detalhes de pilar com os lances seguintes, sapatas S3 a S8, viga alavanca VA1 com S1 e S2,
blocos B1 a B3, estacas, escada E1, muro M1); nenhuma viga detalhada; endereço da obra em branco; 12 folhas.
"""
from __future__ import annotations

import copy

import pytest

from estructo import conferencia as cf
from estructo.conferencia import forma_armacao as fa
from estructo.modelo import arquivo


@pytest.fixture(scope="module")
def _original():
    return arquivo.abrir("exemplos/Edificio-exemplo-completo" + arquivo.EXTENSAO)


@pytest.fixture
def projeto(_original):
    return copy.deepcopy(_original)


def _itens(projeto):
    return {it.codigo: it for it in fa.conferir(projeto, projeto.edificios[0])}


def _fundacao(e):
    return next(p for p in e.pavimentos if p.nome == "Fundação")


def test_exemplo(projeto):
    itens = _itens(projeto)
    assert list(itens) == [f"FR-CON-{k:02d}" for k in range(1, 9)]
    assert itens["FR-CON-01"].situacao == cf.OK
    # S1 e S2 entram pelo detalhe da VA1; vigas ainda não detalhadas não alertam
    assert itens["FR-CON-02"].situacao == cf.OK and "ainda não iniciado: vigas" in itens["FR-CON-02"].observacao
    # a relação de ferros das estacas tem a marca N5 com dois ferros diferentes
    (oc,) = itens["FR-CON-03"].ocorrencias
    assert oc.elemento == "Estacas Ø40" and oc.mensagem.startswith("N5: ferros diferentes com a mesma marca")
    (oc,) = itens["FR-CON-04"].ocorrencias
    assert oc.mensagem == "endereço em branco no carimbo das 12 folhas"
    for k in range(5, 9):
        assert itens[f"FR-CON-{k:02d}"].situacao == cf.NAO_VERIFICAVEL


def test_elemento_renomeado_depois_do_detalhe(projeto):
    e = projeto.edificios[0]
    next(s for s in _fundacao(e).sapatas if s.nome == "S4").nome = "S40"
    next(p for p in e.pilares if p.nome == "P9").nome = "P90"
    oc = {o.elemento: o.mensagem for o in _itens(projeto)["FR-CON-01"].ocorrencias}
    assert oc == {"S4": "S4 do detalhe não existe mais na fôrma (apagado ou renomeado)",
                  "P1=P4=P9 Lances 1 - 6": "P9 do detalhe não existe mais na fôrma (apagado ou renomeado)"}
    # a S40 ficou sem detalhe
    oc2 = _itens(projeto)["FR-CON-02"].ocorrencias
    assert [o.elemento for o in oc2] == ["S40 (Fundação)"]


def test_sapata_sem_detalhe_e_bloco_que_nao_se_detalha(projeto):
    e = projeto.edificios[0]
    e.documentos = [d for d in e.documentos if d.nome not in ("S5", "B2")]
    next(b for b in _fundacao(e).blocos if b.nome == "B2").detalhar = False
    oc = _itens(projeto)["FR-CON-02"].ocorrencias
    assert [o.elemento for o in oc] == ["S5 (Fundação)"]


def test_sapatas_da_alavanca(projeto):
    """Sem o detalhe da VA1, a S1 (divisa) e a S2 (equilíbrio) ficam sem detalhe."""
    e = projeto.edificios[0]
    e.documentos = [d for d in e.documentos if d.nome != "VA1"]
    oc = _itens(projeto)["FR-CON-02"].ocorrencias
    assert sorted(o.elemento for o in oc) == ["S1 (Fundação)", "S2 (Fundação)"]


def test_carimbo(projeto):
    projeto.obra.endereco = "Rua A, 10"
    assert _itens(projeto)["FR-CON-04"].situacao == cf.OK
    projeto.obra.autores = []
    (oc,) = _itens(projeto)["FR-CON-04"].ocorrencias
    assert oc.mensagem.startswith("responsável técnico em branco")
    projeto.edificios[0].folhas = []
    assert _itens(projeto)["FR-CON-04"].situacao == cf.NAO_VERIFICAVEL


def test_sem_detalhes(projeto):
    projeto.edificios[0].documentos = []
    itens = _itens(projeto)
    for c in ("FR-CON-01", "FR-CON-02", "FR-CON-03"):
        assert itens[c].situacao == cf.NAO_VERIFICAVEL


def test_edificio_junta_as_tres_conferencias(projeto):
    codigos = [it.codigo for it in cf.conferir(projeto, projeto.edificios[0])]
    assert [c[:6] for c in codigos] == ["FR-PIL"] * 10 + ["FR-LAJ"] * 17 + ["FR-CON"] * 8   # 11: FR.4b; 12 a 17: FR.5a
