"""K.10f (pedidos do Eng. Rodrigo de 13/11/2026 à tarde): regras de apoio da escada por tipo.

Oráculo: as regras como o Eng. Rodrigo as ditou, caso a caso (tabela de verdade escrita à mão abaixo).
- A escada também pode nascer num bloco de fundação: "Bloco" entra nos tipos de apoio.
- Espinha de peixe: apoio em viga, pilar (ou bloco) no Início E no Fim; senão C-09 "escada não apoiada".
- Balanço: a viga inclinada vai de um pilar a outro (pilar no Início E no Fim); senão C-10 "viga solta no espaço",
  como a viga lançada sem pilar (C-04): fica lançada, mas o processamento não roda.
- Lisa e plissada: nascer em laje (apoio Laje no Início) só no modelo VI; no modelo IV, C-11.
Os três são erros que não recusam o comando (a escada é lançada antes de ganhar os apoios).
"""
import pytest

from estructo.modelo import ERRO, validar
from estructo.modelo import comandos as cmd
from estructo.modelo import elementos as el

from test_escada_k10 import _caso, _pav

A = el.ApoioEscada


def _codigos(proj):
    return sorted({p.chave.split(":")[0] for p in validar(proj) if p.severidade == ERRO and "escadas" in p.caminho
                   and p.chave and p.chave.startswith("C-")})


def _com_bloco(ed):
    fun = _pav(ed, "FUN")
    fun.blocos.append(el.BlocoEstacas("B1", id="B1", origem=(0.0, 0.0),
                                      contorno=[(-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5)]))


def test_bloco_e_tipo_de_apoio():
    assert el.TIPOS_APOIO_ESCADA == ("Viga", "Pilar", "Laje", "Muro", "Bloco")
    assert el.tipo_de_apoio("BlocoEstacas") == "Bloco" and el.tipo_de_apoio("Viga") == "Viga"


def test_apoio_em_bloco_valido():
    proj, ed, e = _caso(tipo="Espinha de peixe")
    _com_bloco(ed)
    e.apoios = [A("B1", "Bloco", "Início"), A("V1", "Viga", "Fim")]
    assert not [p for p in validar(proj) if p.severidade == ERRO and "escadas" in p.caminho]


def test_apoio_em_bloco_com_tipo_errado_e_erro():
    proj, ed, e = _caso(tipo="Espinha de peixe")
    _com_bloco(ed)
    e.apoios = [A("B1", "Viga", "Início"), A("V1", "Viga", "Fim")]
    assert any("é Bloco, não Viga" in p.mensagem for p in validar(proj) if p.severidade == ERRO)


# Tabela de verdade (tipo, apoios, modelo) -> códigos esperados
CASOS = [
    ("Espinha de peixe", [], "IV", ["C-09"]),
    ("Espinha de peixe", [("V1", "Viga", "Início")], "IV", ["C-09"]),
    ("Espinha de peixe", [("V1", "Viga", "Início"), ("P1", "Pilar", "Fim")], "IV", []),
    ("Espinha de peixe", [("L1", "Laje", "Início"), ("P1", "Pilar", "Fim")], "VI", ["C-09"]),   # laje não vale
    ("Espinha de peixe", [("V1", "Viga", "Início"), ("P1", "Pilar", "Patamar")], "IV", ["C-09"]),
    ("Balanço", [], "IV", ["C-10"]),
    ("Balanço", [("V1", "Viga", "Início"), ("P1", "Pilar", "Fim")], "IV", ["C-10"]),           # viga não vale
    ("Lisa", [], "IV", []),
    ("Lisa", [("L1", "Laje", "Início"), ("V1", "Viga", "Fim")], "IV", ["C-11"]),
    ("Lisa", [("L1", "Laje", "Início"), ("V1", "Viga", "Fim")], "VI", []),
    ("Plissada", [("L1", "Laje", "Início")], "IV", ["C-11"]),
    ("Plissada", [("L1", "Laje", "Fim")], "IV", []),            # morrer em laje não é a regra pedida
    ("Plissada", [("L1", "Laje", "Início")], "VI", []),
]


@pytest.mark.parametrize("tipo,apoios,modelo,esperado", CASOS)
def test_tabela_de_regras(tipo, apoios, modelo, esperado):
    proj, ed, e = _caso(tipo=tipo)
    ed.modelo_estrutural = modelo
    e.apoios = [A(*a) for a in apoios]
    assert _codigos(proj) == esperado


def test_balanco_entre_dois_pilares_ok():
    proj, ed, e = _caso(tipo="Balanço")
    p2 = el.Pilar("P2", id="P2", x=4.4, y=3.0, nasce_pavimento_id="FUN", morre_pavimento_id="TER")
    el.sincronizar_lances(ed, p2)
    ed.pilares.append(p2)
    e.apoios = [A("P1", "Pilar", "Início"), A("P2", "Pilar", "Fim")]
    assert _codigos(proj) == []


def test_mensagens():
    proj, ed, e = _caso(tipo="Balanço")
    msg = [p.mensagem for p in validar(proj) if p.chave and p.chave.startswith("C-10")]
    assert msg and "solta no espaço" in msg[0] and "E1" in msg[0]
    proj, ed, e = _caso(tipo="Espinha de peixe")
    msg = [p.mensagem for p in validar(proj) if p.chave and p.chave.startswith("C-09")]
    assert msg and "não está apoiada" in msg[0]


def test_erros_nao_recusam_o_comando():
    """A espinha sem apoios é lançada (como a viga solta), mas fica com o erro."""
    proj, ed, e = _caso(tipo="Lisa")
    h = cmd.Historico(proj)
    nova = el.Escada(nome="E2", id="E2", tipo="Espinha de peixe", pontos=[(0.0, 5.0), (4.05, 5.0)], espelho=0.1875,
                     piso=0.27, desnivel_inicio=3.0, desnivel_fim=0.0)
    h.executar(cmd.criar(ed, nova, "TER"))
    assert any(x.id == "E2" for x in _pav(ed, "TER").escadas)
    assert "C-09" in _codigos(proj)
