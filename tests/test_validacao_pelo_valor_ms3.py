"""MS.3 (11/12/2026, modelador sem travar): a validação guardada pelo valor (consistência por planta, conferência de
cada elemento, cargas pontuais, RPUs e aberturas) dá a mesma lista que a validação refeita do zero, depois de cada
comando. Oráculo: `validar` com todas as memórias vazias (a conta inteira, como antes do MS.3)."""
from __future__ import annotations

from pathlib import Path

import pytest

import estructo.modelo as modelo
from estructo.modelo import arquivo, comandos as cm
from estructo.modelo import consistencia_planta as cp
from estructo.modelo import elementos as el

EXEMPLO = Path(__file__).resolve().parents[1] / "exemplos" / "Edificio-exemplo-completo.estr"


def _esvaziar() -> None:
    modelo._MEMO_ELEMENTOS.esquecer()
    modelo._MEMO_PLANTAS.esquecer()
    cp._MEMO_PLANTAS.esquecer()
    cp._MEMO_SO_PLANTA.esquecer()
    cp._MEMO_APOIADAS = None
    el._MEMO_ABERTURAS = None


def _lista(projeto) -> list:
    return [(p.severidade, p.caminho, p.mensagem, p.chave) for p in modelo.validar(projeto, False)]


def _marcadores(edificio) -> list:
    return [(m.codigo, m.severidade, m.mensagem, m.pavimento_id, m.ponto, m.ids) for m in cp.ocorrencias(edificio)]


def _conferir(projeto) -> None:
    guardada, marcas = _lista(projeto), _marcadores(projeto.edificios[0])
    _esvaziar()
    assert guardada == _lista(projeto)
    _esvaziar()
    assert marcas == _marcadores(projeto.edificios[0])
    _lista(projeto)                       # deixa as memórias cheias para o próximo comando


@pytest.fixture()
def projeto():
    if not EXEMPLO.exists():
        pytest.skip("edifício-exemplo ausente")
    _esvaziar()
    p = arquivo.abrir(str(EXEMPLO))
    yield p
    _esvaziar()


def _tentar(h, *difs) -> None:
    for dif in difs:
        try:
            h.executar(dif)
            return
        except cm.ComandoRecusado:
            continue


def test_comandos_validam_igual_a_conta_inteira(projeto):
    ed = projeto.edificios[0]
    h = cm.Historico(projeto)
    _conferir(projeto)
    pav = max(ed.pavimentos, key=lambda x: len(x.vigas) + len(x.lajes))
    pilar = next(p for p in ed.pilares if p.nasce_pavimento_id != p.morre_pavimento_id)
    passos = [
        lambda: _tentar(h, cm.mover(ed, [pilar.id], 0.07, 0.0), cm.mover(ed, [pilar.id], -0.05, 0.02)),
        lambda: _tentar(h, *(cm.mover(ed, [pav.vigas[1].id], dx, dy)
                             for dx, dy in ((0.0, 0.05), (0.05, 0.0), (0.0, -0.1), (0.3, 0.3)))),
        lambda: h.desfazer(),
        lambda: _tentar(h, cm.apagar(ed, [pav.lajes[0].id])),
        lambda: _tentar(h, cm.mover(ed, [pilar.id], 3.0, 0.0)),        # pilar longe: C-01/C-04 nas plantas
        lambda: h.desfazer() if h.pode_desfazer else None,
        lambda: h.desfazer() if h.pode_desfazer else None,
        lambda: h.refazer() if h.pode_refazer else None,
    ]
    for passo in passos:
        passo()
        _conferir(projeto)


def test_viga_solta_aparece_e_some_pela_memoria(projeto):
    """A viga levada para longe fica solta (C-04): a planta é refeita pelo valor e o marcador entra e sai como na
    conta inteira."""
    ed = projeto.edificios[0]
    pav = max(ed.pavimentos, key=lambda x: len(x.vigas))
    viga = pav.vigas[0]
    _conferir(projeto)
    antes = _marcadores(ed)
    pontos = viga.pontos
    viga.pontos = [[float(q[0]) + 500.0, float(q[1])] for q in pontos]   # lista nova, como o `aplicar` grava
    _conferir(projeto)
    assert any(m[0] == "C-04" and viga.id in m[5] for m in _marcadores(ed))
    viga.pontos = pontos
    _conferir(projeto)
    assert _marcadores(ed) == antes


def test_pilares_da_planta_cobrem_os_que_a_planta_le(projeto):
    """A chave da planta leva todo pilar com lance nela (`_secoes`, `_secoes_do_lance`, os que chegam) e os que
    nascem nela: os outros não entram nas regras da planta."""
    from estructo.modelo.elementos import lances_no_nivel, plantas_do_pilar
    ed = projeto.edificios[0]
    indices = cp._indices_por_cota(ed)
    for pav in ed.pavimentos:
        chave = {p.id for p in cp._pilares_da_planta(ed, pav, indices)}
        for p in ed.pilares:
            le = (any(lances_no_nivel(ed, p, pav.id)) or p.nasce_pavimento_id == pav.id
                  or pav.id in {x.id for x in plantas_do_pilar(ed, p)})
            if le:
                assert p.id in chave, (pav.nome, p.nome)


def test_id_repetido_valida_sem_memoria(projeto):
    """Com ID repetido entre plantas o nome no texto do marcador depende da ordem: a consistência refaz tudo."""
    ed = projeto.edificios[0]
    pavs = [x for x in ed.pavimentos if x.vigas]
    if len(pavs) < 2:
        pytest.skip("precisa de duas plantas com vigas")
    pavs[1].vigas[0].id = pavs[0].vigas[0].id
    assert not cp._ids_sem_repeticao(ed)
    _conferir(projeto)
