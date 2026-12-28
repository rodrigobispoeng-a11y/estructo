"""D-4131: a terça que recebe o suporte da calha e também um guarda-corpo, com as duas torções somadas.

Oráculos, no primeiro teste: a barra entre garfos com uma ponta presa contra o empenamento (`_na_ponta_presa`, pelo método das forças), com os torques da calha e os da força no corrimão à mão. Os outros conferem a soma."""
import math

import numpy as np
import pytest

from estructo.aco import torcao_da_calha as tdc
from estructo.aco import verificacao_edificio as ve
from estructo.aco.apoio_marinheiro import NO_CORRIMAO
from estructo.aco.materiais import GAMA_A1
from estructo.aco.secoes import secao
from estructo.cargas.forca_no_corrimao import montantes
from estructo.modelo import cargas_da_calha as cc
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo.ligacoes_modelo import dos_perfis
from tests.test_carga_da_calha_as9p import TUBO, _entre_garfos, _galpao, _verificador
from tests.test_macros_metalicas_met20d import _por
from tests.test_torcao_do_guarda_corpo_as5e import _a, _na_ponta_presa

HP, L = "HP 250 × 62,0", 5.0


def _com(perfil=HP, guarda=True, calha=cj.RETANGULAR, tercas=None, **v):
    p, e, telha = _galpao(calha, perfil, **(tercas or {}))
    alvo = next(b for b in e.barras_metalicas if b.funcao == "Terça" and min(b.inicio[0], 12 - b.inicio[0]) < 0.01 and (tercas or 4.9 < min(b.inicio[1], b.fim[1]) < 5.1))
    gc = _por(e, cj.GUARDA_CORPO, base=[alvo.id], **v) if guarda else None
    return p, e, alvo, gc, telha


def _peca(v, alvo):
    return next(k for k, q in enumerate(v.pecas) if q.elemento.id == alvo.id)


def _linha(r):
    return next(q for q in r.verificacoes if q.nome == tdc.NOME)


def test_as_duas_torcoes_somadas_a_mao():
    p, e, alvo, gc, _t = _com()
    v = _verificador(p, e)
    k = _peca(v, alvo)
    r = v.peca(k)
    assert not r.motivo
    a, y0 = _a(secao(HP)), min(alvo.inicio[1], alvo.fim[1])
    lista = montantes(e, gc, {b.id: b for b in e.barras_metalicas}, dos_perfis(e)).lista
    do_corrimao = [(m.barra.inicio[1] - y0, 1.5 * m.leva * (m.barra.fim[2] - alvo.inicio[2])) for m in lista]       # 1,0 kN/m no corrimão, com γ = 1,5
    da_calha = [(c.ponto[1] - y0, 1.5 * c.permanente * c.braco + 1.5 * c.variavel * c.braco) for c in cc.do_edificio(e)[0] if c.barra.id == alvo.id]
    assert len(do_corrimao) > 3 and len(da_calha) > 3
    na_ponta = lambda t: max(sum(m * _na_ponta_presa(z, L, a) for z, m in t if 0 < z < L), sum(m * _na_ponta_presa(L - z, L, a) for z, m in t if 0 < z < L))  # noqa: E731
    um, outro = na_ponta(do_corrimao), na_ponta(da_calha)
    calha, _notas = v._da_calha(k, v.pecas[k], v._com(k, "")[1])
    nomes = v._nomes_da(k)
    f = v._fatores[:, [list(v.resultados).index(c) for c in tdc.CASOS]]
    quais = [c for c in range(len(f)) if f[c] == pytest.approx([1.5, 1.5])]
    assert quais
    for c in quais:
        assert calha.direta[0, c].max() == pytest.approx(outro, rel=0.01)                              # sem a força no corrimão
        com = [i for i, n in enumerate(nomes) if n == nomes[c] + NO_CORRIMAO]
        assert len(com) == 2 and all(calha.direta[0, i].max() == pytest.approx(um + outro, rel=0.01) for i in com)
    linha = _linha(r)
    assert linha.combinacao.endswith(NO_CORRIMAO) and next(q for q in linha.passos if q.simbolo.startswith("bimomento")).simbolo == "bimomento da calha e do guarda-corpo"
    # σ = B·ω/Cw, ω = (h − tf)·b/4, ampliada por 1/(1 − o que a flexão e a normal já gastam), que se soma no fim
    s, fyd = secao(HP), v._com(k, "")[1].fy / GAMA_A1
    outras = sum(q.valor for q in linha.passos if q.simbolo in ("Nsd/Nrd", "ΣMsd/Mrd"))
    assert 0.0 < outras < 0.15
    assert linha.x == pytest.approx(L / 2)                    # no meio, onde governam as pontas livres para empenar
    no_meio = sum(m * _entre_garfos(z, L / 2, L, a) for z, m in (*do_corrimao, *da_calha) if 0 < z < L)
    empenamento = no_meio * (s.h - s.tf) * s.b / 4 / s.cw / 1e3 / fyd
    assert linha.aproveitamento == pytest.approx(outras + empenamento / (1 - outras), rel=0.02)


def test_pior_que_cada_uma_e_nao_mais_que_a_soma():
    uso = []
    for guarda, calha in ((True, cj.SEM_CALHA), (False, cj.RETANGULAR), (True, cj.RETANGULAR)):
        p, e, alvo, *_ = _com(guarda=guarda, calha=calha)
        v = _verificador(p, e)
        uso.append(_linha(v.peca(_peca(v, alvo))).aproveitamento)
    so_guarda, so_calha, juntas = uso
    assert max(so_guarda, so_calha) < juntas <= (so_guarda + so_calha) * 1.01
    assert juntas > so_guarda + 0.5 * so_calha


def test_no_tubo_as_torcoes_somam_se_pela_estatica():
    p, e, alvo, _g, _t = _com(TUBO, fixacao=cj.EM_CIMA)
    v = _verificador(p, e)
    k = _peca(v, alvo)
    sem = _verificador(*_com(TUBO, guarda=False)[:2])
    so_calha = np.abs(sem._da_calha(_peca(sem, alvo_de(sem)), sem.pecas[_peca(sem, alvo_de(sem))], sem._com(0, "")[1])[0].direta[1]).max()
    total = sum(abs(float(t[0])) for d in v.corrimao._torques for lista in d.values() for _z, t in lista)
    calha, _n = v._da_calha(k, v.pecas[k], v._com(k, "")[1])
    assert calha.com_a_escada and not calha.direta[[0, 2]].any()
    assert calha.direta[1].max() == pytest.approx(so_calha + total, rel=1e-3)          # uma ponta só segurando a do corrimão (D-3813)
    assert not v.peca(k).motivo


def test_sem_conta_propria_entra_o_limite(monkeypatch):
    """O caminho da escada marinheiro: o bimomento não passa de a·T* (D-3813), com T* a soma de tudo, e se soma ao da calha."""
    from estructo.aco.guarda_corpo_no_portico import DoCorrimao
    monkeypatch.setattr(DoCorrimao, "_tem_conta", lambda self, ident: False)
    p, e, alvo, *_ = _com()
    v = _verificador(p, e)
    k = _peca(v, alvo)
    calha, _n = v._da_calha(k, v.pecas[k], v._com(k, "")[1])
    total, n = sum(abs(float(t[0])) for d in v.corrimao._torques for lista in d.values() for _z, t in lista), calha.direta.shape[1] // 3
    assert calha.direta[0, n:].max() == pytest.approx(calha.direta[0, :n].max() + _a(secao(HP)) * total, rel=1e-3)


def test_trocar_o_perfil_aberto_por_tubo_nao_perde_a_torcao():
    p, e, alvo, *_ = _com()
    v = _verificador(p, e)
    assert "guarda-corpo" in v.peca(_peca(v, alvo), TUBO).motivo


def alvo_de(v):
    return next(p.elemento for p in v.pecas if p.tipo == "Terça" and min(p.elemento.inicio[0], 12 - p.elemento.inicio[0]) < 0.01 and 4.9 < min(p.elemento.inicio[1], p.elemento.fim[1]) < 5.1)


def test_a_ligacao_da_ponta_segura_a_soma():
    momentos = []
    for guarda in (False, True):
        p, e, alvo, *_ = _com(guarda=guarda)
        v = _verificador(p, e)
        k = _peca(v, alvo)
        (nota,) = [n for n in v.peca(k).avisos if "segurar o giro" in n]
        momentos.append(9.80665 * float(nota.split(": ")[1].split()[0].replace(",", ".")))
    assert momentos[1] == pytest.approx(momentos[0] + v.corrimao.nas_pontas[alvo.nome], rel=0.05)


def test_a_telha_nao_conta_com_o_guarda_corpo(monkeypatch):
    p, e, alvo, *_ = _com()
    v = _verificador(p, e)
    monkeypatch.setattr(v, "_telha_no_giro", True)
    r = v.peca(_peca(v, alvo))
    assert any("A telha não conta" in n and "guarda-corpo" in n for n in r.avisos) and not any(q.nome == tdc.tg.NOME for q in r.verificacoes)


def test_perfil_que_nao_aguenta_diz_o_que_fazer():
    p, e, alvo, *_ = _com("W 200 × 15,0")
    v = _verificador(p, e)
    r = v.peca(_peca(v, alvo))
    assert not _linha(r).ok and ve.RESOLVE_NA_ESCADA in r.avisos and tdc.RESOLVE in r.avisos


def test_na_peca_do_vao_o_guarda_corpo_soma_se_ao_contorno():
    """A torção que as ligações do contorno põem na terça ao lado do vão e a do guarda-corpo apoiado nela, na mesma conta."""
    from estructo.criterios.catalogo.metalicas import SEM_PARAFUSO
    from estructo.modelo import Criterio
    from tests.test_aberturas_cobertura_as9d import _com_vao
    p, e, *_ = _com_vao()
    p.criterios[:] = [x for x in p.criterios if x.chave != "metalicas_terca_parafuso"] + [Criterio("metalicas_terca_parafuso", SEM_PARAFUSO, "edifício", e.id)]       # a torção fica no apoio
    v = _verificador(p, e)
    k = next(k for k, q in enumerate(v.pecas) if q.tipo == "Terça" and v.torcao_dos_vaos.na_peca(k, q, v._estacoes[k][1], v.quais_da_succao(k))[0] is not None)
    alvo = v.pecas[k].elemento
    antes, _n = v._da_calha(k, v.pecas[k], v._com(k, "")[1])
    _por(e, cj.GUARDA_CORPO, base=[alvo.id])
    v = _verificador(p, e)
    k = _peca(v, alvo)
    calha, _n = v._da_calha(k, v.pecas[k], v._com(k, "")[1])
    dela = v.corrimao.direta(k, v.pecas[k], v._estacoes[k][1])
    n = len(calha.direta[0]) // 3
    assert antes.direta.shape[1] == n and calha.com_a_escada and math.isfinite(calha.direta.max())
    assert not v.peca(k).motivo
    # nas combinações com o corrimão, a do vão, que é a de antes, e a dele
    assert calha.direta[0, :n].max() == pytest.approx(antes.direta[0].max(), rel=0.05)
    assert (calha.direta[0, n:].max(axis=0) >= 0.95 * (antes.direta[0].max(axis=0).min() + dela[0])).all() and calha.direta[0, n:].max() > dela[0].max() + 0.5 * antes.direta[0].max()
