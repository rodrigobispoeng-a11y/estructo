"""M.2d2: a IA redefine os detalhes típicos inseridos (P.2c) pelo ID do detalhe na biblioteca do escritório (ADR-0008:
o comando de domínio recebe o objeto do detalhe; o envelope recebe o ID).

Oráculo (cálculo à mão, o mesmo caso da P.2c em `test_detalhes_tipicos`): o Gancho está inserido três vezes (duas no
Tipo, uma girada 90°, e uma na Cobertura) e o Outro uma vez. Na biblioteca o Gancho passa a ter a primeira linha de
2 m (era de 1 m) e o nome «Gancho revisado». Redefinir pela IA leva a linha de 2 m e o nome aos três inseridos do
Gancho; os pontos de inserção (1; 2), (5; 2) e (0; 0) e o giro de 90° ficam; o Outro não muda; um desfazer volta a
linha de 1 m nos três. Com `inseridos`, só os pedidos mudam.
"""
from __future__ import annotations

import math

import pytest
from test_detalhes_tipicos import _edificio_com_inseridos

from estructo.aplicacao import catalogo as cat
from estructo.desenho import detalhes_tipicos as dt
from estructo.mcp import sessao as ss
from estructo.mcp.servidor import criar_servidor
from estructo.modelo import Obra, Projeto
from estructo.modelo import comandos as cmd
from tests.test_mcp_m2a import _rodar


@pytest.fixture
def caso(tmp_path):
    e, gancho = _edificio_com_inseridos()
    revisado = dt.de_dict(dt.para_dict(gancho))                     # mesmo id, conteúdo novo
    revisado.nome = "Gancho revisado"
    revisado.primitivas[0].pontos = [(0.0, 0.0), (2.0, 0.0)]
    caminho = tmp_path / ("detalhes-tipicos" + dt.EXTENSAO)
    dt.gravar(dt.BibliotecaDetalhes(detalhes=[revisado]), caminho)
    dt.definir_biblioteca_do_escritorio(caminho)
    proj = Projeto(obra=Obra("O", autores=["A"]), edificios=[e])
    h = cmd.Historico(proj)
    servidor = criar_servidor(ss.Sessao(proj, nivel=ss.NIVEL_EXECUCAO, historico=h, cliente="Claude"))
    yield e, gancho, h, servidor
    dt.definir_biblioteca_do_escritorio(None)


def _linha(d):
    return [tuple(p) for p in dt.de_dict(d.conteudo).primitivas[0].pontos]


def test_redefinir_pelo_id_da_biblioteca_e_desfazer(caso):
    e, gancho, h, servidor = caso
    (lista, erro0), (r, erro) = _rodar(servidor, ("listar_detalhes_tipicos", {}),
                                       ("redefinir_detalhes", {"detalhe_id": gancho.id}))
    assert not erro0 and lista["itens"] == [{"id": gancho.id, "nome": "Gancho revisado", "categoria": "Vigas",
                                    "inseridos": 3, "a_redefinir": 3}]
    assert not erro and r["resultado"] == ss.EXECUTADA, r
    inseridos = cmd.detalhes_inseridos(e, gancho.id)
    assert [_linha(d) for _p, d in inseridos] == [[(0.0, 0.0), (2.0, 0.0)]] * 3
    assert [d.texto for _p, d in inseridos] == ["Gancho revisado"] * 3
    assert [tuple(d.pontos[0]) for _p, d in inseridos] == [(1.0, 2.0), (5.0, 2.0), (0.0, 0.0)]
    assert e.pavimentos[0].desenhos[1].angulo == pytest.approx(math.pi / 2)
    assert dt.de_dict(e.pavimentos[0].desenhos[2].conteudo).nome == "Outro"
    h.desfazer()
    assert [_linha(d) for _p, d in cmd.detalhes_inseridos(e, gancho.id)] == [[(0.0, 0.0), (1.0, 0.0)]] * 3


def test_so_os_pedidos_e_recusas(caso):
    e, gancho, _h, servidor = caso
    cobertura = cmd.detalhes_inseridos(e, gancho.id)[2][1].id
    (r, erro), (r2, erro2), (r3, erro3) = _rodar(
        servidor, ("redefinir_detalhes", {"detalhe_id": gancho.id, "inseridos": [cobertura]}),
        ("redefinir_detalhes", {"detalhe_id": "nao-existe"}),
        ("redefinir_detalhes", {"detalhe_id": gancho.id, "inseridos": [cobertura]}))
    assert not erro and r["resultado"] == ss.EXECUTADA, r
    assert [_linha(d) for _p, d in cmd.detalhes_inseridos(e, gancho.id)] == [
        [(0.0, 0.0), (1.0, 0.0)], [(0.0, 0.0), (1.0, 0.0)], [(0.0, 0.0), (2.0, 0.0)]]
    assert not erro2 and r2["resultado"] == ss.RECUSADA_VALIDACAO and "não existe" in r2["motivo"]
    assert not erro3 and r3["resultado"] == ss.RECUSADA_VALIDACAO and "nada muda" in r3["motivo"]


def test_sem_biblioteca_recusa(caso):
    _e, gancho, _h, servidor = caso
    dt.definir_biblioteca_do_escritorio(None)
    (r, erro), = _rodar(servidor, ("redefinir_detalhes", {"detalhe_id": gancho.id}))
    assert not erro and r["resultado"] == ss.RECUSADA_VALIDACAO and "biblioteca" in r["motivo"]
    assert cat.CATALOGO["redefinir_detalhes"].nivel == cat.MODELAGEM
