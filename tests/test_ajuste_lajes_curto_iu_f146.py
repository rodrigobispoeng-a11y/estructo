"""IU.F146 (20/12/2026, comandos ≤ 50 ms): o ajuste das lajes do comando mais curto, com o mesmo resultado.

- a divisão das lajes (D-510) só olha as lajes cuja caixa toca um trecho de eixo que o comando pôs ou tirou;
- as ligações pela face (FA.1) guardadas pelo valor das entradas;
- as condições de abrir a laje avaliadas só até a primeira verdadeira;
- a laje aberta ou fechada pelo ajuste é cópia rasa (o `aplicar` copia fundo para o modelo).

Oráculo: o ajuste de sempre (sem o filtro, sem a memória, contas inteiras), comando a comando: apagar, mover e esticar
cada viga dos pavimentos do edifício-modelo e lançar vigas que dividem lajes dão a mesma diferença (todos os campos de
todas as entradas, ids novos em sequência fixa) e o mesmo edifício depois de executar, desfazer e refazer. Nas obras
reais, `tools/bench/ajustar_lajes_iguais.py` (main × ramo, 11 obras, 1.140 comandos: iguais)."""
from __future__ import annotations

import copy
import dataclasses
import itertools
import json

import pytest

from estructo.modelo import comandos as cm
from estructo.modelo import contorno_lajes as cl
from estructo.modelo import elementos as el
from estructo.modelo.elementos import Viga
from tools.exemplo_3d import edificio_exemplo
import estructo.planta as pl


def _plano(x):
    if dataclasses.is_dataclass(x) and not isinstance(x, type):
        return {f.name: _plano(getattr(x, f.name)) for f in dataclasses.fields(x)}
    if isinstance(x, dict):
        return {str(k): _plano(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_plano(v) for v in x]
    if isinstance(x, (set, frozenset)):
        return sorted(repr(_plano(v)) for v in x)
    return x


def _texto(x) -> str:
    return json.dumps(_plano(x), sort_keys=True, default=repr)


def _sempre(monkeypatch):
    """O ajuste de antes do IU.F146: sem o filtro das lajes, sem a memória das ligações e com cópias fundas."""
    monkeypatch.setattr(cl, "_perto_dos_eixos_mudados", lambda lajes, a, b: list(lajes))
    monkeypatch.setattr(pl, "ligacoes_pela_face", pl._ligacoes_pela_face)
    monkeypatch.setattr(cl.copy, "copy", copy.deepcopy)


def _comandos(ed, pav):
    """(rótulo, função que planeja) de cada comando do retrato."""
    saida = []
    for v in pav.vigas:
        saida.append((f"apagar {v.nome}", lambda v=v: cm.apagar(ed, [v.id], propagar=True)))
        saida.append((f"mover {v.nome}", lambda v=v: cm.mover(ed, [v.id], 0.0, 0.05)))
        a, b = v.pontos[0], v.pontos[1]
        d = max(((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5, 1e-9)
        ponto = (a[0] + (a[0] - b[0]) / d * 0.3, a[1] + (a[1] - b[1]) / d * 0.3)
        saida.append((f"esticar {v.nome}", lambda v=v, p=ponto: cm.mover_vertice(ed, v.id, 0, p, pav.id)))
    for lj in pav.lajes:                               # uma viga que corta cada laje ao meio (D-510)
        xs = [q[0] for q in lj.contorno]
        ys = [q[1] for q in lj.contorno]
        if not xs:
            continue
        y = (min(ys) + max(ys)) / 2
        nova = Viga(id=f"v99-{pav.nome}-{lj.nome}", nome="V99", b=0.14, h=0.40, pontos=[(min(xs), y), (max(xs), y)])
        saida.append((f"dividir {lj.nome}", lambda n=nova: cm.criar(ed, copy.deepcopy(n), pav.id)))
    return saida


def _retrato(monkeypatch, base) -> list[str]:
    seq = itertools.count()
    monkeypatch.setattr(el, "_novo_id", lambda: f"novo-{next(seq)}")
    pl._MEMO_LIGACOES.clear()
    ed = copy.deepcopy(base)
    from estructo.modelo import Obra, Projeto
    hist = cm.Historico(Projeto(obra=Obra("X", autores=["A"]), edificios=[ed]))
    hist.conferir_depois = True
    saida = []
    for pav in ed.pavimentos:
        for rotulo, planejar in _comandos(ed, pav):
            try:
                dif = cl.ajustar_lajes(ed, planejar())
            except cm.ComandoRecusado as recusa:
                saida.append(f"{pav.nome} {rotulo} recusado {recusa}")
                continue
            saida.append(f"{pav.nome} {rotulo} {_texto(dif)}")
            try:
                hist.executar(dif)
            except cm.ComandoRecusado as recusa:
                saida.append(f"recusado {recusa}")
                continue
            depois = _texto(pav)
            hist.desfazer()
            hist.refazer()
            assert _texto(pav) == depois
            hist.desfazer()
            saida.append(_texto(pav))
    return saida


def test_ajuste_igual_ao_de_sempre(monkeypatch):
    base = edificio_exemplo()
    novo = _retrato(monkeypatch, base)
    with monkeypatch.context() as m:
        _sempre(m)
        sempre = _retrato(m, base)
    assert len(novo) == len(sempre) > 50
    assert any("dividir" in r and '"novo-' in r for r in novo)    # houve laje dividida no retrato
    for a, b in zip(novo, sempre):
        assert a == b


def test_ligacoes_guardadas_iguais_e_listas_novas():
    eixos = [[(0.0, 0.0), (5.0, 0.0)], [(2.5, 0.07), (2.5, 4.0)], [(0.0, 4.0), (5.0, 4.0)]]
    pilar = ((4.8, -0.1), (5.2, -0.1), (5.2, 0.1), (4.8, 0.1))
    faixas = [(0, ((0.0, -0.07), (5.0, -0.07), (5.0, 0.07), (0.0, 0.07)))]
    pl._MEMO_LIGACOES.clear()
    esperado = pl._ligacoes_pela_face(eixos, [pilar], faixas)
    assert esperado                                         # a V2 apoia na face da V1
    a = pl.ligacoes_pela_face(eixos, [pilar], faixas)
    b = pl.ligacoes_pela_face([list(e) for e in eixos], [list(pilar)], [(0, list(faixas[0][1]))])
    assert a == b == esperado and a is not b
    a.clear()
    assert pl.ligacoes_pela_face(eixos, [pilar], faixas) == esperado
    outro = [list(e) for e in eixos]
    outro[1][0] = (2.5, 0.2)                                # mudou a entrada: conta de novo
    assert pl.ligacoes_pela_face(outro, [pilar], faixas) == pl._ligacoes_pela_face(outro, [pilar], faixas)


@pytest.mark.parametrize("longe", [True, False])
def test_filtro_das_lajes_pela_caixa(longe):
    class L:
        def __init__(self, contorno):
            self.contorno = contorno
    laje = L([(0.0, 0.0), (4.0, 0.0), (4.0, 4.0), (0.0, 4.0)])
    antes = [[(0.0, 0.0), (4.0, 0.0)], [(10.0, 0.0), (10.0, 4.0)]]
    x = 10.2 if longe else 4.03                              # a 3 cm da caixa: dentro da folga de 5 cm
    depois = [[(0.0, 0.0), (4.0, 0.0)], [(x, 0.0), (x, 4.0)]]
    assert cl._perto_dos_eixos_mudados([laje], antes, depois) == ([] if longe else [laje])
    assert cl._perto_dos_eixos_mudados([laje], antes, [list(e) for e in antes]) == [laje]   # nada mudou: todas
