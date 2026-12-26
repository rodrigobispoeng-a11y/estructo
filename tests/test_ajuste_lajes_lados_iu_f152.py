"""IU.F152 (20/12/2026, comandos ≤ 50 ms): o ajuste das lajes do comando mais curto, com o mesmo resultado.

- as condições de abrir (cobertura pelos eixos e perda de apoio) lado a lado: os lados longe do que mudou contados uma
  vez só, e o apoio de depois só nos lados perto e paralelos a um trecho mexido (`_abre_pelos_lados`);
- os trechos dos eixos perto de cada contorno por uma comparação vetorial (`_EixosComCaixas`) e as faixas de cada lado
  pela triagem do contorno (`para_contorno`);
- os lances dos pilares no nível pelos índices das ocorrências (`lances_no_nivel_de_todos`, oráculo no IU.F143);
- o «antes» da laje aberta ou fechada por cópia rasa.

Oráculo: o ajuste de antes (as duas condições inteiras, `contorno_coberto` e `_perdeu_apoio`, a triagem lado a lado,
`_eixos_perto` em laço, os lances pilar a pilar e cópias fundas), comando a comando no edifício-modelo (o retrato do
IU.F146: mesma diferença e mesmo edifício depois de executar, desfazer e refazer). Nas obras reais,
`tools/bench/ajustar_lajes_iguais.py` (main × ramo)."""
from __future__ import annotations

import copy
import random

from estructo.modelo import comandos as cm
from estructo.modelo import contorno_lajes as cl
from estructo.modelo import elementos as el
from tests.test_ajuste_lajes_curto_iu_f146 import _retrato, _texto
from tools.exemplo_3d import edificio_exemplo


def _de_antes(monkeypatch):
    def abre(contorno, perto, eixos_antes, eixos, faixas_antes, faixas):
        eixos_antes = [list(t) for t in eixos_antes.trechos]
        eixos = [list(t) for t in eixos.trechos]
        return ((not cl.contorno_coberto(contorno, eixos) and cl.contorno_coberto(contorno, eixos_antes))
                or cl._perdeu_apoio(contorno, contorno, faixas_antes, faixas))
    monkeypatch.setattr(cl, "_abre_pelos_lados", abre)
    triagem = cl._triagem_das_faixas

    def sem_contorno(faixas, folga):
        t = triagem(faixas, folga)
        if t is not None:
            t.para_contorno = lambda contorno: t                     # a triagem de cada lado, como antes
        return t
    monkeypatch.setattr(cl, "_triagem_das_faixas", sem_contorno)
    cl._TRIAGEM.clear()
    monkeypatch.setattr(el, "lances_no_nivel_de_todos",
                        lambda ed, pav_id, preferir="sobe": [el.lance_no_nivel(ed, p, pav_id, preferir)
                                                             for p in ed.pilares])
    monkeypatch.setattr(cl.copy, "copy", copy.deepcopy)


def test_ajuste_igual_ao_de_antes(monkeypatch):
    base = edificio_exemplo()
    cl._TRIAGEM.clear()
    novo = _retrato(monkeypatch, base)
    with monkeypatch.context() as m:
        _de_antes(m)
        antes = _retrato(m, base)
    cl._TRIAGEM.clear()
    assert len(novo) == len(antes) > 50
    assert sum('"sem_contorno": true' in r or '"contorno": []' in r for r in novo) > 0   # houve laje aberta
    for a, b in zip(novo, antes):
        assert a == b


def test_eixos_com_caixas_iguais_ao_laco():
    rnd = random.Random(152)
    for _ in range(200):
        eixos = [[(rnd.uniform(0, 20), rnd.uniform(0, 20)) for _ in range(rnd.randint(2, 4))] for _ in range(30)]
        eixos.append([(5.0, 5.0), (9.0, 5.0)])                            # um trecho sobre o lado
        x0, y0 = rnd.uniform(0, 15), rnd.uniform(0, 15)
        contorno = [(x0, y0), (x0 + 4, y0), (x0 + 4, y0 + 3), (x0, y0 + 3)]
        assert cl._EixosComCaixas(eixos).perto(contorno) == cl._eixos_perto(contorno, eixos)
    assert cl._EixosComCaixas([[(5.0, 5.0), (9.0, 5.0)]]).perto([(5, 5), (9, 5), (9, 8)]) == [((5.0, 5.0), (9.0, 5.0))]


def test_triagem_do_contorno_igual_a_do_lado():
    rnd = random.Random(1520)
    faixas = []
    for _ in range(80):
        a = (round(rnd.uniform(0, 30), 2), round(rnd.uniform(0, 30), 2))
        c = (a[0] + rnd.choice([0.0, rnd.uniform(-6, 6)]), a[1] + rnd.choice([0.0, rnd.uniform(-6, 6)]))
        b = rnd.choice([0.12, 0.14, 0.20, 0.0])
        faixas.append((a, c, -b / 2, b / 2))
    triagem = cl._triagem_das_faixas(faixas, cl.FOLGA_APOIO)
    assert triagem is not None
    vistos = 0
    for _ in range(300):
        x0, y0 = rnd.uniform(-2, 28), rnd.uniform(-2, 28)
        contorno = [(x0, y0), (x0 + rnd.uniform(0.5, 8), y0), (x0 + rnd.uniform(0.5, 8), y0 + rnd.uniform(0.5, 8)),
                    (x0 - rnd.uniform(0, 2), y0 + rnd.uniform(0.5, 8))]
        do_contorno = triagem.para_contorno(contorno)
        for a, b in zip(contorno, contorno[1:] + contorno[:1]):
            comp = ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5
            esperado = triagem(a, b, comp)
            assert do_contorno(a, b, comp) == esperado
            vistos += bool(esperado)
        assert cl.apoio_por_lado(contorno, faixas) == [
            cl._apoio_do_lado(a, b, faixas, triagem, cl.FOLGA_APOIO)
            for a, b in zip(contorno, contorno[1:] + contorno[:1])]
    assert vistos > 50


def test_antes_raso_nao_divide_valor_com_o_modelo():
    """O «antes» raso só é seguro porque `aplicar` dá à laje do modelo cópias novas em todos os campos: depois de
    executar, desfazer e refazer, nenhum campo mutável do modelo é o mesmo objeto do «antes» ou do «depois»."""
    ed = edificio_exemplo()
    from estructo.modelo import Obra, Projeto
    hist = cm.Historico(Projeto(obra=Obra("X", autores=["A"]), edificios=[ed]))
    vistos = 0
    for pav in ed.pavimentos:
        for v in list(pav.vigas):
            dif = cl.ajustar_lajes(ed, cm.apagar(ed, [v.id], propagar=True))
            lajes = [e for e in dif.alterados if e.tipo == "Laje"]
            if not lajes:
                continue
            retrato = _texto(pav)
            hist.executar(dif)
            for passo in (hist.desfazer, hist.refazer, hist.desfazer):
                for e in lajes:
                    modelo = next(x for x in pav.lajes if x.id == e.id)
                    for nome, valor in vars(modelo).items():
                        if isinstance(valor, (list, dict)) or hasattr(valor, "__dataclass_fields__"):
                            assert valor is not getattr(e.antes, nome, None), nome
                            assert valor is not getattr(e.depois, nome, None), nome
                passo()
            assert _texto(pav) == retrato
            vistos += 1
            if vistos >= 6:
                return
    assert vistos
