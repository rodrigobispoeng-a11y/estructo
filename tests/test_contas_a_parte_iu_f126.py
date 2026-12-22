"""IU.F126 (16/12/2026, cortar os tempos do modelador): a 2ª etapa do redesenho com uma volta a mais entre as figuras e o
desenho, só com as contas que leem as figuras (linhas dos vizinhos, arestas livres das lajes, caixa, índices), e a região
mexida da cobertura dos vizinhos pelo casamento dos mesmos objetos.

Oráculos: a planta desenhada inteira numa vista nova (retrato do MS.2); as contas feitas na hora pelo redesenho de
sempre; e, para a região mexida, a conta da IU.F121 escrita aqui de novo (diferença por igualdade de todos os contornos e
`_caixas_cruzam` caixa a caixa)."""
from __future__ import annotations

import random
from collections import Counter

import pytest

from tests.test_duas_etapas_iu_f105 import _igual_a_inteira, montado  # noqa: F401  (fixture)


def _apagar(ed, h, cm, viga):
    from estructo.modelo.contorno_lajes import ajustar_lajes
    return h.executar(ajustar_lajes(ed, cm.apagar(ed, [viga.id])))


def test_contas_feitas_antes_e_usadas_no_desenho(qtbot, montado, monkeypatch):  # noqa: F811
    from estructo import planta as pl
    ed, pav, vista, h, cm = montado
    assert vista.etapa2_contas_a_parte
    vista.aplicar(_apagar(ed, h, cm, pav.vigas[len(pav.vigas) // 2]))
    vista._etapa2_depois_do_quadro()                 # 1ª volta: as figuras
    figuras = vista._figuras_etapa2[1]
    vista._preparar_contas(figuras)                   # 2ª volta: as contas (a que `_etapa2_preparar` faz)
    esperadas = vista._contas_previas[2]
    chamadas = []
    for nome in ("linhas_visiveis_dos_vizinhos", "arestas_livres_das_lajes"):
        original = getattr(pl, nome)
        monkeypatch.setattr(pl, nome, lambda *a, _o=original, _n=nome, **k: (chamadas.append(_n), _o(*a, **k))[1])
    vista._etapa2_desenhar()                         # 3ª volta: o desenho, sem refazer as contas
    assert chamadas == []
    assert vista.figuras is figuras
    assert vista.linhas_vizinhos is esperadas["vizinhos"][1]
    assert vista._arestas_laje is esperadas["arestas"][1]
    assert vista._contas_previas is None              # valem uma vez
    monkeypatch.undo()
    _igual_a_inteira(vista)
    # as mesmas contas feitas na hora
    assert esperadas["vizinhos"][1] == pl.linhas_visiveis_dos_vizinhos(figuras, vista._tipos_dos_vizinhos())
    assert esperadas["caixa"] == pl.caixa(figuras)


def test_em_tres_voltas_sozinha(qtbot, montado):  # noqa: F811
    ed, pav, vista, h, cm = montado
    vista.aplicar(_apagar(ed, h, cm, pav.vigas[len(pav.vigas) // 3]))
    vista._etapa2_depois_do_quadro()
    qtbot.waitUntil(lambda: not vista._etapa2_pendente, timeout=2000)
    assert vista._figuras_etapa2 is None and vista._contas_previas is None
    _igual_a_inteira(vista)


def test_visibilidade_mudou_entre_as_voltas_refaz_a_conta(qtbot, montado, monkeypatch):  # noqa: F811
    from estructo import planta as pl
    ed, pav, vista, h, cm = montado
    vista.aplicar(_apagar(ed, h, cm, pav.vigas[len(pav.vigas) // 2]))
    vista._etapa2_depois_do_quadro()
    vista._preparar_contas(vista._figuras_etapa2[1])
    visivel = vista.visivel_no_modelo
    monkeypatch.setattr(vista, "visivel_no_modelo", lambda t: t != "Pilar" and visivel(t))   # pilares ocultos no meio
    chamadas = []
    original = pl.linhas_visiveis_dos_vizinhos
    monkeypatch.setattr(pl, "linhas_visiveis_dos_vizinhos", lambda *a, **k: (chamadas.append(1), original(*a, **k))[1])
    vista._etapa2_desenhar()
    assert chamadas                                  # a conta guardada era com os pilares: refeita
    assert "Pilar" not in vista._tipos_dos_vizinhos()


def test_figuras_outras_nao_usam_as_contas(qtbot, montado):  # noqa: F811
    ed, pav, vista, h, cm = montado
    vista.aplicar(_apagar(ed, h, cm, pav.vigas[len(pav.vigas) // 2]))
    vista._etapa2_depois_do_quadro()
    vista._preparar_contas(list(vista._figuras_etapa2[1]))      # outra lista (cópia): não vale para estas figuras
    assert vista._contas_previas_de(vista._figuras_etapa2[1]) is None
    assert vista._contas_previas is None


def test_desligada_desenha_na_volta_das_figuras(qtbot, montado, monkeypatch):  # noqa: F811
    ed, pav, vista, h, cm = montado
    monkeypatch.setattr(type(vista), "etapa2_contas_a_parte", False)
    vista.aplicar(_apagar(ed, h, cm, pav.vigas[len(pav.vigas) // 2]))
    vista._etapa2_depois_do_quadro()
    qtbot.waitUntil(lambda: not vista._etapa2_pendente, timeout=2000)
    _igual_a_inteira(vista)


# --- a região mexida da cobertura pelo casamento dos mesmos objetos --------------------------------------------------
def _regiao_como_na_iu_f121(antes, agora, margem):
    """A conta da IU.F121 (antes da IU.F126): diferença por igualdade e cada caixa contra cada mexida."""
    from estructo.planta import _caixa_dos_aneis, _caixas_cruzam
    mexidas, todos = [], []
    for velhos, novos in zip(antes, agora):
        cv, cn = Counter(velhos), Counter(novos)
        for c in (cv - cn) + (cn - cv):
            caixa = _caixa_dos_aneis((c,), margem)
            if caixa is not None:
                mexidas.append(caixa)
        todos.extend(cv | cn)
    if not mexidas:
        return None
    regiao = list(mexidas)
    for c in todos:
        caixa = _caixa_dos_aneis((c,), margem)
        if caixa is not None and any(_caixas_cruzam(caixa, m, 0.0) for m in mexidas):
            regiao.append(caixa)
    return regiao


def _quadrado(x, y, lado):
    return ((x, y), (x + lado, y), (x + lado, y + lado), (x, y + lado))


@pytest.mark.parametrize("semente", range(12))
def test_regiao_mexida_igual_a_da_iu_f121(semente):
    from estructo.planta import _regiao_mexida_da_cobertura
    rnd = random.Random(semente)
    base = [_quadrado(rnd.uniform(0, 30), rnd.uniform(0, 30), rnd.uniform(0.2, 6)) for _ in range(60)]
    velhos = list(base) + [base[3], base[3]]                       # repetidos
    novos = list(base)
    for k in rnd.sample(range(len(novos)), 5):                    # mudados
        novos[k] = _quadrado(rnd.uniform(0, 30), rnd.uniform(0, 30), rnd.uniform(0.2, 6))
    for k in rnd.sample(range(len(novos)), 5):                    # iguais, mas outro objeto
        novos[k] = tuple(tuple(p) for p in novos[k])
    novos.append(tuple(tuple(p) for p in base[3]))                 # um dos repetidos, igual por valor
    novos.insert(rnd.randrange(len(novos)), _quadrado(40, 40, 1))  # novo
    rnd.shuffle(novos)
    antes, agora = (tuple(velhos), tuple(base[:5])), (tuple(novos), tuple(base[:5]))
    margem = 0.1
    esperada = _regiao_como_na_iu_f121(antes, agora, margem)
    achada = _regiao_mexida_da_cobertura(antes, agora, margem)
    assert esperada is not None and achada is not None
    assert {tuple(map(float, c)) for c in achada} == set(esperada)
    assert _regiao_mexida_da_cobertura(antes, antes, margem) is None
    mesmo_valor = (tuple(tuple(tuple(p) for p in c) for c in velhos), antes[1])
    assert _regiao_mexida_da_cobertura(antes, mesmo_valor, margem) is None     # outros objetos, mesmos contornos
