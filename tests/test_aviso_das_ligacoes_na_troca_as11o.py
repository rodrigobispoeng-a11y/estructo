"""AS.11o: a proposta da troca de perfis avisa as ligações que deixam de atender. Oráculo: o edifício verificado de novo com a proposta aplicada."""
from dataclasses import replace

import pytest

from estructo.aco import verificacao_edificio as ve
from estructo.aco import troca_perfis as tp
from estructo.modelo import barras_de_aco as ba
from estructo.modelo import comandos as cm
from tests.test_escada_com_giro_as11 import _escada, _guarda_corpo, _mezanino, _verificar

COMECO = "Deixam de atender com os perfis propostos: "


def _caso(guarda_corpo: bool):
    p, e = _mezanino()
    c = _escada(e)
    if guarda_corpo:
        _guarda_corpo(e, c)
    return p, e, {i for k, i in c.barras.items() if "." not in k}


def _reprovadas(r) -> dict[str, float]:
    return {x.nome: x.aproveitamento for x in r.perfis if x.verificado and not x.ok}


def test_avisa_as_que_reprovam_depois_de_aplicar():
    p, e, quadro = _caso(True)
    antes = _verificar(p, e)
    assert not _reprovadas(antes)
    r = tp.otimizar(p, e, ids=quadro)
    cm.aplicar(e, ba.trocar_perfis(e, r.trocas))
    ruins = _reprovadas(_verificar(p, e))
    assert ruins and not r.impedimento and r.avisos[0].startswith(COMECO)
    for nome, a in ruins.items():
        assert f"{nome} (solda da viga do lado na tampa, {100 * a:.0f} %)" in r.avisos[0]
    assert r.avisos[0].count(" %)") == len(ruins)
    assert not any(a.startswith("Ficam com o perfil de agora") for a in r.avisos)


def test_sem_aviso_quando_todas_atendem():
    p, e, quadro = _caso(False)
    r = tp.otimizar(p, e, ids=quadro)
    assert any(g.muda for g in r.grupos) and not any(a.startswith(COMECO) for a in r.avisos)


@pytest.fixture(scope="module")
def resultado():
    p, e, _quadro = _caso(False)
    return _verificar(p, e)


def _reprovando(r, nomes, a: float = 1.5):
    def ruim(x):
        v = x.verificacoes[0]
        return replace(x, verificacoes=(replace(v, solicitante=a * v.resistente, aproveitamento=a), *x.verificacoes[1:]))
    return replace(r, perfis=[ruim(x) if x.nome in nomes and not x.barras else x for x in r.perfis])


def test_so_as_que_atendiam(resultado):
    """A que já reprovava não entra, mesmo que outra peça passe a responder por ela."""
    antes = _reprovando(resultado, {"EL1-travessas"})
    depois = _reprovando(resultado, {"EL1-travessas", "EL1-P1"})
    depois.perfis = [replace(x, elemento_id="outra") if x.nome == "EL1-travessas" else x for x in depois.perfis]
    aviso, = tp._ligacoes_que_deixam(antes, depois)                           # noqa: SLF001
    assert "EL1-P1 (" in aviso and "travessas" not in aviso
    assert tp._deixam_de_atender(antes, depois, set()) == []                  # noqa: SLF001


def test_muitas_em_ordem_e_infinita(resultado):
    nomes = [x.nome for x in resultado.perfis if not x.barras and x.verificado]
    assert len(set(nomes)) > 6
    aviso, = tp._ligacoes_que_deixam(resultado, _reprovando(resultado, set(nomes), float("inf")))             # noqa: SLF001
    assert aviso.count("não resiste") == 6 and f" e mais {len(set(nomes)) - 6}." in aviso


def _suporte(a: float | None, *lugares, motivo: str = "", nome: str = "TR1"):
    q = () if a is None else (ve.Verificacao("Flexão da chapa", a, 1.0, "kN·m", a, "ELU1"),)
    return ve.SuporteVerificado(lugares[0][1][0], f"Suportes de {nome}", ve.SUPORTE, "Chapa", "", 0.1, (0.0, 0.0), 0.0, (), verificacoes=q, motivo=motivo,
                                detalhe=None if motivo else ve.DetalheDoSuporte(None, None, 0.0, lugares))


def _avisos(antes, depois) -> list[str]:
    return tp._ligacoes_que_deixam(ve.ResultadoMetalicas(suportes=antes), ve.ResultadoMetalicas(suportes=depois))        # noqa: SLF001


def test_suportes_com_o_mesmo_nome():
    """Cada tamanho de chapa tem a sua linha, todas com o nome da macro: vale o lugar da chapa."""
    um, outro = ("v1", ("t1",)), ("v2", ("t1", "t2"))
    aviso, = _avisos([_suporte(1.01, um), _suporte(0.90, outro)], [_suporte(1.02, um), _suporte(1.60, outro)])
    assert "Suportes de TR1 (flexão da chapa, 160 %)" in aviso and "102" not in aviso
    aviso, = _avisos([_suporte(0.80, um), _suporte(0.90, outro)], [_suporte(1.90, um), _suporte(1.05, outro)])
    assert "190 %" in aviso and "105" not in aviso
    # sem macro, o nome leva o perfil, que mudou: a que já reprovava não é nova
    assert _avisos([_suporte(1.50, um, nome="terças Ue 150")], [_suporte(1.40, um, nome="terças Ue 200")]) == []


def test_a_que_perde_a_verificacao():
    um = ("v1", ("t1",))
    aviso, = _avisos([_suporte(0.80, um)], [_suporte(None, um, motivo="não cabe")])
    assert aviso.startswith("Ficam sem verificação com os perfis propostos: Suportes de TR1 (não cabe).")
    assert _avisos([_suporte(None, um, motivo="não cabe")], [_suporte(None, um, motivo="não cabe")]) == []
