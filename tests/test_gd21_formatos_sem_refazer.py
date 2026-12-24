"""GD.21 (22/12/2026): a planta que sobe de formato até caber (D-1493) não refaz a cada formato o corte, as cotas
automáticas, a caixa nem o documento do desenho. Oráculo: as mesmas folhas geradas com tudo refeito a cada tentativa
(as memórias tiradas do `info`), como antes."""
from __future__ import annotations

import re
from dataclasses import asdict

import pytest

from estructo.desenho import cotagem_automatica as ca
from estructo.desenho import gerar_folhas as gf
from estructo.desenho import planta_folha as plf
from estructo.modelo import comandos as cm
from estructo.modelo.pranchas import CriteriosPranchas
from tests.test_planta_corte_na_folha_27_11 import _edificio, _retangulo

ID = re.compile(r"[0-9a-f]{32}|[0-9a-f]{8}-[0-9a-f-]{27}|\b[0-9a-f]{12}\b")


def _gerada(monkeypatch, largura, altura, refazer: bool):
    """(retrato da folha e dos desenhos, chamadas de cada conta) da planta de `largura` × `altura` mm em 1:50."""
    projeto, ed, pav, hist = _edificio()
    chamadas = {"planta": [], "corte": [], "cotar": 0, "documento": 0, "texto": 0}

    def planta(pid, escala=None):
        chamadas["planta"].append((escala, len(pav.desenhos)))
        return _retangulo(largura + 1000 * len(pav.desenhos), altura), escala or 50

    def corte(pid, escala=None):
        chamadas["corte"].append(escala)
        return _retangulo(20000, 30000, "CORTE")

    def contar(modulo, nome, chave, vale=lambda *a: True):
        original = getattr(modulo, nome)

        def contada(*a, **k):
            chamadas[chave] += bool(vale(*a))
            return original(*a, **k)
        m.setattr(modulo, nome, contada)
    with monkeypatch.context() as m:
        contar(ca, "cotar", "cotar")
        contar(plf, "documento", "documento", lambda tipo, *a: tipo == plf.TIPO_PLANTA)
        contar(plf, "_texto_e_assinatura", "texto")
        if refazer:
            original = gf._planta_e_corte_no_formato

            def sem_memoria(*a):
                for k in ("caixas", "cotas", "textos", "separadas"):
                    a[-1].pop(k)
                return original(*a)
            m.setattr(gf, "_planta_e_corte_no_formato", sem_memoria)
        r = gf.gerar(ed, {"formas"}, [pav.id], CriteriosPranchas(), planta=planta, corte=corte)
    ed.folhas.extend(r.novas)
    hist.executar(r.diferenca)
    docs = [asdict(d) for d in ed.documentos if plf.e_desenho_da_tela(d)]
    for d in docs:
        if "dxf" in d["aplicacao"]:                     # o texto traz a data e o GUID do arquivo
            d["aplicacao"].update(dxf=None, assinatura=d["aplicacao"]["assinatura"][1])
    ordem = {}
    retrato = ID.sub(lambda m: f"#{ordem.setdefault(m[0], len(ordem))}", repr(
        [[asdict(f) for f in ed.folhas], docs, [asdict(v) for v in ed.vistas_folha],
         [asdict(d) for d in pav.desenhos], [asdict(x) for x in ed.cotagens], r.resumo, r.nao_couberam]))
    cm.reverter(ed, r.diferenca)
    return retrato, r.novas[0].formato, chamadas, len(pav.desenhos)


@pytest.mark.parametrize("largura, altura", [(12000, 8000), (40000, 20000), (62000, 25000), (90000, 30000)])
def test_mesma_folha_sem_refazer_a_cada_formato(monkeypatch, largura, altura):
    nova, formato, contas, sobra = _gerada(monkeypatch, largura, altura, refazer=False)
    antes, formato_antes, contas_antes, _s = _gerada(monkeypatch, largura, altura, refazer=True)
    assert (nova, formato) == (antes, formato_antes)
    assert sobra == 0                                   # o desfazer tira também as cotas automáticas
    assert contas["cotar"] == 1
    # só o desenho que achou lugar vira documento: um, ou dois se a planta cai de escala e volta ao menor formato
    assert contas["documento"] == (2 if largura == 90000 else 1) <= contas_antes["documento"]
    assert contas["texto"] == 2                         # GD.32: o da planta e o do corte, uma vez cada
    assert len(contas["corte"]) == len(set(contas["corte"])) and len(contas["planta"]) == len(set(contas["planta"]))
    if largura >= 62000:                                # vários formatos tentados
        assert formato.startswith("A0") and contas_antes["cotar"] > 1
